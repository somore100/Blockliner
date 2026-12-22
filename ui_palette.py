# Blockliner: ui_palette.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Block palette, categories, languages and the settings dialog."""

import block_look
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk
import os
import shutil
import language_scaffold
import perf_log
import autosave
import palette_search
import language_groups
import language_switch
import ui_filepicker
import json
from scroll_modes import SCROLL_MODE_CHOICES, normalize_mode
import block_zoom
from block_split import SELECT_MODE_CHOICES, normalize_select_mode
import clean_undo
from canvas_view import (
    DEFAULT_ZOOM_AROUND,
    DEFAULT_ZOOM_SPEED,
    DEFAULT_ZOOM_STYLE,
    DEFAULT_ZOOM_FEEL,
    ZOOM_FEEL_CHOICES,
    ZOOM_STYLE_CHOICES,
    LOD_MODE_CHOICES,
    ZOOM_AROUND_CHOICES,
    ZOOM_SPEED_CHOICES,
    lod_auto,
    lod_mode,
    zoom_feel,
)
from code_sync import SYNC_MODE_CHOICES, normalize_sync_mode
from ui_common import (
    CATEGORY_COLORS,
    DARK_BG,
    DARK_BORDER,
    DARK_FG,
    DARK_HOVER,
    DARK_PANEL,
    KEYBIND_ACTIONS,
    LANGUAGE_EXTENSIONS,
    ORDER_CONFLICT_CHOICES,
    PRESET_LANGUAGES,
    SAVE_FORMAT_CHOICES,
    get_block_attr,
    normalize_save_format,
    keybind_from_event,
    keybind_label,
    safe_grab_set,
)
from ui_widgets import PaletteBlockItem


SETTINGS_SECTION_ORDER = (
    "General",
    "Languages",
    "Block palette",
    "Canvas",
    "Code panel",
    "Running code",
    "Files",
    "Shortcuts",
    "AI",
    "Help",
)


class PaletteMixin:
    def language_kinds(self):
        """{language: kind} from each language's manifest.json ('code' when it says nothing)."""
        kinds = {}
        for d in os.listdir(self.languages_path) if os.path.isdir(self.languages_path) else []:
            if not os.path.isdir(os.path.join(self.languages_path, d)):
                continue
            try:
                with open(os.path.join(self.languages_path, d, "manifest.json"), "r", encoding="utf-8") as f:
                    manifest = json.load(f)
            except (OSError, ValueError):
                manifest = None
            kinds[d] = language_groups.kind_of(manifest)
        return kinds

    def language_kind(self, lang):
        """One language's kind ('code', 'text', ...) from its manifest.json."""
        try:
            with open(os.path.join(self.languages_path, lang, "manifest.json"), "r", encoding="utf-8") as f:
                return language_groups.kind_of(json.load(f))
        except (OSError, ValueError, TypeError):
            return "code"

    def get_available_languages(self):
        """Available languages in the dropdown's order (built-ins first, then
        the user's own), without section headings."""
        if not os.path.exists(self.languages_path):
            return ["python"]
        return language_groups.ordered(self.language_kinds(), PRESET_LANGUAGES)

    def language_dropdown_values(self):
        """The main dropdown's rows: languages, with section headings when
        more than one kind of language exists."""
        if not os.path.exists(self.languages_path):
            return ["python"]
        return language_groups.dropdown_values(self.language_kinds(), PRESET_LANGUAGES)

    def refresh_language_list(self):
        """
        Re-scan languages/ from disk and update the dropdown. The main
        language list is normally only set once at startup (and patched
        by + Lang / delete Lang), so a folder added or removed by hand
        outside the app - e.g. in a file manager or terminal - won't
        show up or disappear on its own until this runs (or the app
        restarts, which does the same scan).
        """
        available = self.get_available_languages()
        self.lang_combo['values'] = self.language_dropdown_values()

        if self.current_language not in available:
            fallback = available[0] if available else "python"
            messagebox.showwarning(
                "Language Missing", f"'{self.current_language}' no longer has a folder on disk.\n\nSwitching to '{fallback}'."
            )
            self.lang_var.set(fallback)
            self.on_language_change()

        self.maybe_notify("Languages Refreshed", f"Found {len(available)} language(s):\n{', '.join(available)}")

    def open_block_chooser_dialog(self, container_list, insert_at=None):
        """A small search box over the palette's blocks, for a container's body ("+ Add Block") and for the "+"
        between blocks. container_list None means the workspace itself; insert_at None means the end."""
        dialog = tk.Toplevel(self)
        dialog.title("Add Block")
        dialog.configure(bg=DARK_PANEL)
        dialog.transient(self)
        x, y = self.winfo_pointerxy()
        x = max(0, min(x - 170, dialog.winfo_screenwidth() - 340))
        y = max(0, min(y - 20, dialog.winfo_screenheight() - 440))
        dialog.geometry(f"340x420+{x}+{y}")

        term = tk.StringVar(master=dialog)
        entry = tk.Entry(dialog, textvariable=term, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, font=("Segoe UI", 11))
        entry.pack(fill=tk.X, padx=10, pady=(10, 6), ipady=4)
        hint = tk.Label(dialog, text="Type to search, Enter to add", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8))
        hint.pack(side=tk.BOTTOM, pady=(0, 6))
        body = tk.Frame(dialog, bg=DARK_PANEL)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))
        listbox = tk.Listbox(
            body,
            bg=DARK_BG,
            fg=DARK_FG,
            selectbackground=DARK_HOVER,
            selectforeground=DARK_FG,
            activestyle="none",
            highlightthickness=0,
            relief=tk.FLAT,
            font=("Segoe UI", 10),
            exportselection=False,
        )
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        found = []

        def select(i):
            if found:
                i = max(0, min(i, len(found) - 1))
                listbox.selection_clear(0, tk.END)
                listbox.selection_set(i)
                listbox.see(i)

        def fill(*_):
            scored = []
            for category in self.get_ordered_categories():
                blocks = sorted(self.blocks_by_category.get(category, []), key=lambda b: get_block_attr(b, "display_name", ""))
                scored += [(self.block_match_score(b, category, term.get()), category, b) for b in blocks]
            if term.get().strip():
                scored.sort(key=lambda s: -s[0])  # best first; equal scores keep palette order
            found[:] = [(c, b) for s, c, b in scored if s > 0]
            listbox.delete(0, tk.END)
            for i, (category, block_module) in enumerate(found):
                listbox.insert(tk.END, f"  {get_block_attr(block_module, 'display_name', 'Unknown')}    \u00b7 {category}")
                listbox.itemconfigure(i, foreground=CATEGORY_COLORS.get(category, "#ffffff"))
            select(0)

        def choose(_event=None):
            picked = listbox.curselection()
            if not picked:
                return "break"
            block_module = found[picked[0]][1]
            dialog.destroy()
            self.add_block_to_workspace(block_module, container_list=container_list, insert_at=insert_at)
            return "break"

        def step(delta):
            picked = listbox.curselection()
            select((picked[0] if picked else -1) + delta)
            return "break"

        term.trace_add("write", fill)
        fill()
        entry.bind("<Down>", lambda e: step(1))
        entry.bind("<Up>", lambda e: step(-1))
        entry.bind("<Return>", choose)
        listbox.bind("<ButtonRelease-1>", choose)
        listbox.bind("<Return>", choose)
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        dialog.term, dialog.listbox, dialog.found, dialog.choose = term, listbox, found, choose
        safe_grab_set(dialog)
        entry.focus_set()
        return dialog

    def get_ordered_categories(self):
        """
        All currently-populated categories in their persisted display
        order. Any category that exists in the palette but isn't in the
        saved order yet (a brand-new one, or the very first run) gets
        appended alphabetically and the order is persisted, so nothing
        is ever silently missing from the palette.
        """
        present = set(self.blocks_by_category.keys())
        ordered = [c for c in self.category_order if c in present]
        missing = sorted(present - set(ordered))
        if missing:
            ordered.extend(missing)
            self.category_order = ordered
            self.settings["category_order"] = self.category_order
            self.save_app_settings()
        return ordered

    def category_options_menu(self, category, event):
        """Small popup menu from a category's gear icon: recolor or reorder it."""
        menu = tk.Menu(self, tearoff=0, bg=DARK_PANEL, fg=DARK_FG, activebackground=DARK_HOVER, activeforeground=DARK_FG)
        menu.add_command(label=f"\U0001f3a8 Change '{category}' Color", command=lambda: self.change_category_color(category))
        menu.add_separator()
        menu.add_command(label="\u25b2 Move Up", command=lambda: self.reorder_category(category, -1))
        menu.add_command(label="\u25bc Move Down", command=lambda: self.reorder_category(category, 1))
        self.popup_menu(menu, event.x_root, event.y_root)

    def change_category_color(self, category):
        """Open a native color picker and persist the chosen color for this category."""
        current = CATEGORY_COLORS.get(category, "#ffffff")
        chosen = colorchooser.askcolor(color=current, title=f"Color for '{category}'")
        if chosen and chosen[1]:
            CATEGORY_COLORS[category] = chosen[1]
            self.settings.setdefault("category_colors", {})[category] = chosen[1]
            self.save_app_settings()
            self.refresh_palette()

    def reorder_category(self, category, delta):
        """Move a category up/down in the palette's display order."""
        ordered = self.get_ordered_categories()
        if category not in ordered:
            return
        idx = ordered.index(category)
        new_idx = idx + delta
        if 0 <= new_idx < len(ordered):
            ordered[idx], ordered[new_idx] = ordered[new_idx], ordered[idx]
            self.category_order = ordered
            self.settings["category_order"] = ordered
            self.save_app_settings()
            self.refresh_palette()

    def block_match_score(self, block, category, term):
        """How well a block matches the search words (0 = not at all). See palette_search."""
        desc = get_block_attr(block, "description", "") or get_block_attr(block, "block_ui_description", {}).get("description", "")
        kw = get_block_attr(block, "keywords", []) or []
        return palette_search.score(
            term,
            {
                "name": get_block_attr(block, "display_name", ""),
                "description": desc,
                "category": category,
                "keywords": " ".join(kw) if isinstance(kw, list) else str(kw),
                "id": (getattr(self, "_block_ids", {}).get(id(block)) or "").replace("_", " "),
            },
        )

    def search_blocks(self, blocks, category, term):
        """Blocks matching the search box (all of them when it is empty), best matches first."""
        if not term.strip():
            return list(blocks)
        scored = [(self.block_match_score(b, category, term), b) for b in blocks]
        return [b for sc, b in sorted(scored, key=lambda p: -p[0]) if sc > 0]

    def _palette_signature(self, search_term):
        """Everything that decides what the palette shows (without a search): same value = same palette."""
        cats = tuple(
            (
                c,
                tuple(
                    (
                        get_block_attr(b, "id", None) or get_block_attr(b, "display_name", ""),
                        get_block_attr(b, "display_name", ""),
                        get_block_attr(b, "description", "") or "",
                    )
                    for b in self.blocks_by_category[c]
                ),
            )
            for c in self.get_ordered_categories()
            if c in self.blocks_by_category
        )
        return (
            self.current_language,
            cats,
            tuple(sorted(CATEGORY_COLORS.items())),
            bool(self.settings.get("animate_blocks", False)),
            block_look.current,
        )

    def build_palette(self):
        """Build the block palette. Opening a file or switching layers asks for a rebuild every time; when nothing
        the palette shows has changed, the ~450 widgets of the last build are kept (rebuilding them was the
        slowest part of opening a file on a desktop where every widget costs a round trip to the display)."""
        search_term = self.search_var.get().lower()
        if not search_term.strip():
            sig = self._palette_signature(search_term)
            if sig == getattr(self, "_palette_sig", None) and self.palette_frame.winfo_children():
                return
            self._palette_sig = sig
        else:
            self._palette_sig = None
        for widget in self.palette_frame.winfo_children():
            widget.destroy()

        self.palette_library_section(search_term)

        if not self.blocks_by_category:
            tk.Label(
                self.palette_frame,
                text=f"No blocks for '{self.current_language}'\n\nAdd blocks to:\nlanguages/{self.current_language}/blocks/",
                bg=DARK_PANEL,
                fg="#888888",
                font=("Segoe UI", 9),
                justify=tk.CENTER,
            ).pack(pady=50)
            return

        if not self.settings.get("animate_blocks", False):
            self._build_palette_progressive(search_term)
            return

        # "Switch Animation" setting: each header/item still gets built
        # fully immediately (all the actual widget construction below is
        # unchanged) - only the .pack() call that makes each one visible
        # gets deferred a little further than the last, so they cascade
        # in instead of all appearing in the same frame. Off by default
        # so browsing/searching stays instant; this is purely a look.
        animate = self.settings.get("animate_blocks", False)
        stagger_ms = 35
        self._palette_delay_index = 0

        def place(widget, **pack_kwargs):
            if not animate:
                widget.pack(**pack_kwargs)
                return
            delay = self._palette_delay_index * stagger_ms
            self._palette_delay_index += 1

            def do_pack():
                try:
                    if widget.winfo_exists():
                        widget.pack(**pack_kwargs)
                except tk.TclError:
                    pass  # palette was torn down before this fired - fine to ignore

            self.after(delay, do_pack)

        for category in self.get_ordered_categories():
            if category not in self.blocks_by_category:
                continue
            blocks_in_category = self.search_blocks(self.blocks_by_category[category], category, search_term)

            if not blocks_in_category:
                continue

            # Category header
            category_header = tk.Frame(self.palette_frame, bg=DARK_PANEL)

            color = CATEGORY_COLORS.get(category, "#ffffff")

            tk.Label(category_header, text="▼", bg=DARK_PANEL, fg=color, font=("Segoe UI", 8)).pack(side=tk.LEFT, padx=5)

            tk.Label(category_header, text=category.upper(), bg=DARK_PANEL, fg=color, font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)

            tk.Label(category_header, text=f"({len(blocks_in_category)})", bg=DARK_PANEL, fg="#666666", font=("Segoe UI", 8)).pack(
                side=tk.LEFT, padx=3
            )

            gear_label = tk.Label(category_header, text="\u2699", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 9), cursor="hand2")
            gear_label.pack(side=tk.LEFT, padx=6)
            gear_label.bind("<Button-1>", lambda e, cat=category: self.category_options_menu(cat, e))

            place(category_header, fill=tk.X, pady=(10, 2))

            # Category blocks
            for block_module in sorted(blocks_in_category, key=lambda x: get_block_attr(x, "display_name", "")):
                item = PaletteBlockItem(
                    self.palette_frame,
                    block_module,
                    self.add_block_to_workspace,
                    self.can_drop_block_at,
                    self.add_block_from_drop,
                    self.show_drop_indicator,
                )
                place(item, fill=tk.X, **item.pack_options)

    PALETTE_CHUNK = 12  # block rows built per idle step after the first category

    def _build_palette_progressive(self, search_term):
        """Fast first paint: the first category with its blocks now, then
        every other category header, then the remaining block rows a few at
        a time (each slid in under its own header). A newer build (search,
        language switch) cancels the rest of an older one."""
        self._palette_gen = getattr(self, "_palette_gen", 0) + 1
        gen = self._palette_gen
        cats = []
        for category in self.get_ordered_categories():
            if category in self.blocks_by_category:
                found = self.search_blocks(self.blocks_by_category[category], category, search_term)
                if found:
                    cats.append(
                        (category, found if search_term.strip() else sorted(found, key=lambda x: get_block_attr(x, "display_name", "")))
                    )
        if not cats:
            return
        last = {}  # category -> widget the next row goes after

        def header(category, count):
            w = self._palette_header(category, count)
            w.pack(fill=tk.X, pady=(10, 2))
            last[category] = w

        def row(category, block_module):
            item = PaletteBlockItem(
                self.palette_frame,
                block_module,
                self.add_block_to_workspace,
                self.can_drop_block_at,
                self.add_block_from_drop,
                self.show_drop_indicator,
            )
            item.pack(fill=tk.X, after=last[category], **item.pack_options)
            last[category] = item

        first, blocks = cats[0]
        header(first, len(blocks))
        for b in blocks:
            row(first, b)
        pending = [(c, b) for c, bl in cats[1:] for b in bl]

        def headers():
            if gen != self._palette_gen:
                return
            for c, bl in cats[1:]:
                header(c, len(bl))
            self.after_idle(rows)

        def rows():
            if gen != self._palette_gen:
                return
            try:
                for c, b in pending[: self.PALETTE_CHUNK]:
                    row(c, b)
            except tk.TclError:
                return  # palette torn down meanwhile
            del pending[: self.PALETTE_CHUNK]
            if pending:
                self.after(1, rows)

        self.after_idle(headers)

    def _palette_header(self, category, count):
        """A category title row (colour, name, count, gear menu)."""
        category_header = tk.Frame(self.palette_frame, bg=DARK_PANEL)
        color = CATEGORY_COLORS.get(category, "#ffffff")
        tk.Label(category_header, text="▼", bg=DARK_PANEL, fg=color, font=("Segoe UI", 8)).pack(side=tk.LEFT, padx=5)
        tk.Label(category_header, text=category.upper(), bg=DARK_PANEL, fg=color, font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        tk.Label(category_header, text=f"({count})", bg=DARK_PANEL, fg="#666666", font=("Segoe UI", 8)).pack(side=tk.LEFT, padx=3)
        gear_label = tk.Label(category_header, text="\u2699", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 9), cursor="hand2")
        gear_label.pack(side=tk.LEFT, padx=6)
        gear_label.bind("<Button-1>", lambda e, cat=category: self.category_options_menu(cat, e))
        return category_header

    def refresh_palette(self):
        """Refresh the palette when language or search changes"""
        self.build_palette()

    def filter_palette(self, *args):
        """Typing in the search box: the palette follows it after a short pause (Enter does it at once). With the
        'live_search' setting off it waits for Enter."""
        if not self.search_var.get():
            self.refresh_palette()
        elif self.settings.get("live_search", True):
            # a short pause after the last key, so a fast typist builds the palette once
            job = getattr(self, "_search_job", None)
            if job is not None:
                self.after_cancel(job)
            self._search_job = self.after(250, self._run_palette_search)

    def _run_palette_search(self):
        self._search_job = None
        self.refresh_palette()

    def on_language_pick(self, event=None):
        """The user chose a language in the dropdown. A file has one language,
        so a switch that would leave a UI design behind is refused, and one that
        clears blocks asks first (Cancel puts the dropdown back)."""
        if not getattr(self, "tabs", None):
            return self.on_language_change()
        tab = self.tabs[self.active_tab_index]
        new, old = self.lang_var.get(), tab["language"]
        if language_groups.is_heading(new):  # a section heading is not a language
            self.lang_var.set(old)
            return
        info = language_switch.assess(tab, new)
        what = language_switch.verdict(info)
        ending = language_switch.extension_for(old, LANGUAGE_EXTENSIONS)
        this_file = f"'{tab['title']}' is a {old} file" + (f" ({ending})" if ending else "")
        if what == "refuse":
            self.lang_var.set(old)
            messagebox.showinfo(
                "Language",
                f"{this_file} with UI design(s): {', '.join(info['ui_nodes'])}.\n\n"
                f"A UI design belongs to one language and UI library, so this file stays {old}.\n"
                f"Make a new file in {new} for that language, or remove the UI node first.",
            )
            return
        if what == "ask":
            names = info["with_blocks"]
            shown = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")
            if not messagebox.askyesno(
                "Switch language?",
                f"{this_file}. Blocks can't be converted between languages.\n\n"
                f"Switching to {new} empties the blocks of: {shown}.\n\n"
                f"Cancel keeps the file as it is. Continue?",
            ):
                self.lang_var.set(old)
                return
            language_switch.clear_blocks(tab)
        self.on_language_change()

    def on_language_change(self, event=None):
        """Handle language change"""
        self.current_language = self.lang_var.get()
        if getattr(self, "tabs", None):
            self.tabs[self.active_tab_index]["language"] = self.current_language
        self.load_blocks_for_language(self.current_language)
        self.load_and_merge_custom_blocks()  # Re-merge custom blocks
        self.refresh_palette()
        self.project_blocks.clear()
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        self.update_generated_code()

    def add_language_dialog(self):
        """Prompt user to add a new language folder"""

        def create_language():
            new_lang = entry.get().strip().lower()
            problem = language_scaffold.name_problem(new_lang)
            if problem:
                messagebox.showwarning("Invalid", problem, parent=dialog)
                return
            if os.path.exists(os.path.join(self.languages_path, new_lang)):
                messagebox.showwarning("Exists", f"Language '{new_lang}' already exists.", parent=dialog)
                return
            why = language_scaffold.run_problem(run_var.get(), ending_var.get())
            if why:
                messagebox.showwarning("Run command", why, parent=dialog)
                return
            token = comment_var.get().strip() or "#"
            try:
                language_scaffold.write_starter(
                    self.languages_path, new_lang, token, language_scaffold.run_recipe_from(run_var.get(), ending_var.get())
                )
            except (OSError, ValueError) as e:
                messagebox.showerror("Could not create", str(e), parent=dialog)
                return
            self.maybe_notify("Created", f"Language '{new_lang}' created with a starter Raw Code block.")
            dialog.destroy()

            # Refresh the list and offer the new language; switching asks first
            # when it would empty the open file's blocks (Cancel keeps the old language).
            self.lang_combo['values'] = self.language_dropdown_values()
            self.lang_var.set(new_lang)
            self.on_language_pick()

        dialog = tk.Toplevel(self)
        dialog.title("Add New Language")
        dialog.geometry("420x300")
        dialog.configure(bg=DARK_PANEL)
        dialog.transient(self)
        safe_grab_set(dialog)

        tk.Label(dialog, text="Enter language name:", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 10)).pack(pady=10)

        entry = tk.Entry(dialog, bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 10))
        entry.pack(pady=5, padx=10)
        entry.focus()

        # Optional: how a comment starts (node markers use it) and how a file of this language is run.
        form = tk.Frame(dialog, bg=DARK_PANEL)
        form.pack(fill=tk.X, padx=14)
        comment_var, run_var, ending_var = tk.StringVar(master=dialog, value="#"), tk.StringVar(master=dialog), tk.StringVar(master=dialog)
        for row, (text, var, width) in enumerate(
            (("Comment starts with:", comment_var, 6), ("Run command (optional):", run_var, 24), ("File ending (optional):", ending_var, 8))
        ):
            tk.Label(form, text=text, bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9), anchor="w").grid(
                row=row, column=0, sticky="w", pady=2
            )
            tk.Entry(form, textvariable=var, width=width, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, font=("Consolas", 10)).grid(
                row=row, column=1, sticky="w", padx=(6, 0), pady=2
            )
        tk.Label(
            dialog,
            text="Run command: the program and its arguments, e.g.  php {file}  (the file is added at the end if you leave {file} out). "
            "Leave it empty and the language can't be run until you add a \"run\" recipe to its manifest.json.",
            bg=DARK_PANEL,
            fg="#888888",
            font=("Segoe UI", 8),
            wraplength=390,
            justify=tk.LEFT,
        ).pack(fill=tk.X, padx=14, pady=(4, 0))
        dialog.fields = {"name": entry, "comment": comment_var, "run": run_var, "ending": ending_var}
        dialog.create = create_language

        btn_frame = tk.Frame(dialog, bg=DARK_PANEL)
        btn_frame.pack(pady=10)
        ttk.Button(btn_frame, text="Create", command=create_language).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Return>", lambda e: create_language())
        dialog.bind("<Escape>", lambda e: dialog.destroy())
        return dialog

    def _open_file_language(self):
        tabs = getattr(self, "tabs", None)
        return tabs[self.active_tab_index]["language"] if tabs else None

    def delete_language_dialog(self, lang=None):
        """Delete a language's entire folder (default: the current one), after confirming."""
        lang = lang or self.lang_var.get()
        langs = self.get_available_languages()

        if len(langs) <= 1:
            messagebox.showwarning("Can't Delete", "You need at least one language to remain.")
            return

        lang_path = os.path.join(self.languages_path, lang)
        confirm = messagebox.askyesno(
            "Delete Language",
            f"Delete language '{lang}'?\n\n"
            f"This permanently removes the folder:\n{lang_path}\n\n"
            f"All blocks (including custom ones) defined only for '{lang}' will be lost.\n"
            + (f"The open file is {lang}, so its blocks are emptied too.\n" if self._open_file_language() == lang else "")
            + "This cannot be undone.",
        )
        if not confirm:
            return

        try:
            shutil.rmtree(lang_path)
        except Exception as e:
            messagebox.showerror("Delete Failed", f"Could not delete '{lang}':\n{e}")
            return

        # Also drop any saved custom blocks tagged for this language, so
        # they don't linger in custom_blocks.json pointing at a language
        # that no longer exists.
        self.custom_blocks = [cb for cb in self.load_custom_blocks_data() if cb.get("language", "all") != lang]
        self.save_custom_blocks_data(self.custom_blocks)

        langs.remove(lang)
        self.lang_combo['values'] = self.language_dropdown_values()
        if self.lang_var.get() == lang:
            self.lang_var.set(langs[0])
            if getattr(self, "tabs", None):
                language_switch.clear_blocks(self.tabs[self.active_tab_index])  # said so in the question above
            self.on_language_change()
        self.maybe_notify("Deleted", f"Language '{lang}' deleted.")

    def settings_dialog(self):
        """App settings: default language, run/compile commands, and
        delete-confirmation preference. Nothing here applies until you
        hit Save & Close - Cancel discards changes."""
        dialog = tk.Toplevel(self)
        dialog.title("Settings")
        dialog.geometry("700x620")
        dialog.configure(bg=DARK_PANEL)
        dialog.transient(self)
        safe_grab_set(dialog)

        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        header = tk.Frame(dialog, bg="#569cd6", height=50)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="\u2699 Settings", bg="#569cd6", fg="#000000", font=("Segoe UI", 13, "bold")).pack(
            side=tk.LEFT, padx=20, pady=15
        )

        # Scrollable body: the rows can outgrow a small screen, and Save & Close
        # must stay reachable, so only this part scrolls.
        scroll_holder = tk.Frame(dialog, bg=DARK_PANEL)
        body_canvas = tk.Canvas(scroll_holder, bg=DARK_PANEL, highlightthickness=0)
        body_scroll = ttk.Scrollbar(scroll_holder, orient="vertical", command=body_canvas.yview)
        body = tk.Frame(body_canvas, bg=DARK_PANEL)
        body_canvas.create_window((0, 0), window=body, anchor="nw", tags="body")
        body.bind("<Configure>", lambda e: body_canvas.configure(scrollregion=body_canvas.bbox("all")))
        body_canvas.bind("<Configure>", lambda e: body_canvas.itemconfigure("body", width=e.width))
        scrollbar_shown = [False]

        def body_yscroll(first, last):
            body_scroll.set(first, last)
            needed = float(first) > 0 or float(last) < 1
            if needed != scrollbar_shown[0]:
                scrollbar_shown[0] = needed
                if needed:
                    body_scroll.pack(side=tk.RIGHT, fill=tk.Y)
                else:
                    body_scroll.pack_forget()

        body_canvas.configure(yscrollcommand=body_yscroll)

        def body_wheel(e):
            if e.num == 4 or (e.num != 5 and getattr(e, "delta", 0) > 0):
                body_canvas.yview_scroll(-1, "units")
            else:
                body_canvas.yview_scroll(1, "units")

        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            dialog.bind(seq, body_wheel)

        # One page per category; the list on the left switches pages. Rows
        # below go into whichever page section() opened last.
        sections, cur = {}, [body]

        def section(name):
            if name not in sections:
                sections[name] = tk.Frame(body, bg=DARK_PANEL)
            cur[0] = sections[name]

        def add_row(label_text, help_text=None):
            row = tk.Frame(cur[0], bg=DARK_PANEL)
            row.pack(fill=tk.X, pady=(0, 4))
            tk.Label(row, text=label_text, bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold"), width=20, anchor="w").pack(side=tk.LEFT)
            return row

        def add_help(text):
            tk.Label(
                cur[0], text=text, bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8, "italic"), anchor="w", justify=tk.LEFT, wraplength=460
            ).pack(fill=tk.X, pady=(0, 12))

        section("Languages")
        # --- Default language ---
        row = add_row("Default language:")
        lang_var = tk.StringVar(value=self.settings.get("default_language", "python"))
        lang_combo = ttk.Combobox(row, textvariable=lang_var, values=self.get_available_languages(), state="readonly", width=20)
        lang_combo.pack(side=tk.LEFT)
        add_help("Which language loads automatically the next time Blockliner starts.")

        # --- Languages (these act at once, not on Save) ---
        row = add_row("Languages:")
        manage_var = tk.StringVar(value=self.lang_var.get())
        manage_combo = ttk.Combobox(row, textvariable=manage_var, values=self.get_available_languages(), state="readonly", width=12)
        manage_combo.pack(side=tk.LEFT)

        def refresh_lang_lists():
            langs = self.get_available_languages()
            manage_combo["values"] = lang_combo["values"] = langs
            if manage_var.get() not in langs:
                manage_var.set(self.lang_var.get())
            if lang_var.get() not in langs:
                lang_var.set(self.lang_var.get())

        def add_lang():
            child = self.add_language_dialog()
            dialog.wait_window(child)
            if dialog.winfo_exists():
                safe_grab_set(dialog)
                refresh_lang_lists()
                manage_var.set(self.lang_var.get())

        def delete_lang():
            self.delete_language_dialog(manage_var.get())
            refresh_lang_lists()

        def rescan():
            self.refresh_language_list()
            refresh_lang_lists()

        for text, cmd in (("+ Add\u2026", add_lang), ("\U0001f5d1 Delete\u2026", delete_lang), ("\U0001f504 Rescan", rescan)):
            ttk.Button(row, text=text, command=cmd, style="Toolbar.TButton").pack(side=tk.LEFT, padx=(4, 0))
        add_help(
            "Add a new language folder, delete the chosen one (its folder and blocks), or rescan "
            "languages/ after changing it outside the app. These happen at once, not on Save."
        )

        section("Running code")
        # --- Python command ---
        row = add_row("Python command:")
        python_cmd_var = tk.StringVar(value=self.settings.get("python_command", "python3"))
        tk.Entry(
            row,
            textvariable=python_cmd_var,
            bg=DARK_BG,
            fg=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
            width=22,
        ).pack(side=tk.LEFT, ipady=3)
        add_help(
            "Command used to run generated Python code (e.g. 'python3' or 'python'). If it is not found, python, python3 and py are tried."
        )

        # --- missing packages ---
        import ui_runwindow

        row = add_row("Missing packages:")
        install_labels = dict(ui_runwindow.INSTALL_MODES)
        install_var = tk.StringVar(value=install_labels.get(self.settings.get("auto_install_deps", "ask"), install_labels["ask"]))
        ttk.Combobox(row, textvariable=install_var, values=list(install_labels.values()), state="readonly", width=22).pack(side=tk.LEFT)
        add_help(
            "When a run stops on a missing Python package: ask before installing it, install it automatically, or just say what to install. "
            "Packages go into Blockliner's own virtual environment, never your system Python."
        )

        # --- C++ compiler ---
        row = add_row("C++ compiler:")
        cpp_var = tk.StringVar(value=self.settings.get("cpp_compiler", "g++"))
        tk.Entry(
            row,
            textvariable=cpp_var,
            bg=DARK_BG,
            fg=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
            width=22,
        ).pack(side=tk.LEFT, ipady=3)
        add_help("Command used to compile generated C++ code.")

        # --- Terminal command ---
        row = add_row("Terminal command:")
        terminal_var = tk.StringVar(value=self.settings.get("terminal_command", "gnome-terminal --"))
        tk.Entry(
            row,
            textvariable=terminal_var,
            bg=DARK_BG,
            fg=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
            width=22,
        ).pack(side=tk.LEFT, ipady=3)
        add_help(
            "How 'Run in Terminal' opens a terminal window. Linux desktops vary - try "
            "'gnome-terminal --', 'xterm -e', or 'mate-terminal --' depending on what's installed."
        )

        section("General")
        # --- Confirm before delete ---
        confirm_var = tk.BooleanVar(value=self.settings.get("confirm_delete", True))
        tk.Checkbutton(
            cur[0],
            text="Ask for confirmation before deleting blocks",
            variable=confirm_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        # --- Success notification popups ---
        notify_var = tk.BooleanVar(value=self.settings.get("show_notifications", True))
        tk.Checkbutton(
            cur[0],
            text="Show confirmation popups (e.g. \"Block deleted successfully\")",
            variable=notify_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        section("Block palette")
        row = add_row("Look:")
        look_labels = dict(block_look.CHOICES)
        look_var = tk.StringVar(value=look_labels.get(self.settings.get("look"), look_labels[block_look.DEFAULT]))
        ttk.Combobox(row, textvariable=look_var, values=list(look_labels.values()), state="readonly", width=20).pack(side=tk.LEFT)
        add_help("Colorful: blocks and the palette in their category colors, with icons and more room. Plain: dark rows.")
        # --- Switch animation ---
        animate_var = tk.BooleanVar(value=self.settings.get("animate_blocks", False))
        tk.Checkbutton(
            cur[0],
            text="Animate the block palette loading in (cascades in instead of appearing instantly)",
            variable=animate_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        live_search_var = tk.BooleanVar(value=bool(self.settings.get("live_search", True)))
        tk.Checkbutton(
            cur[0],
            text="Search blocks while typing (off: press Enter to search)",
            variable=live_search_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        section("Canvas")
        coords_var = tk.BooleanVar(value=bool(self.settings.get("show_coords", False)))
        tk.Checkbutton(
            cur[0],
            text="Show x/y numbers on the canvas grid (Files and Nodes layers)",
            variable=coords_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        # --- Zoomed far out: what boxes look like ---
        row = add_row("Zoomed far out:")
        row.pack_configure(pady=(8, 4))
        lod_labels = dict(LOD_MODE_CHOICES)
        lod_var = tk.StringVar(value=lod_labels[lod_mode(self.settings)])
        ttk.Combobox(row, textvariable=lod_var, values=[v for _k, v in LOD_MODE_CHOICES], state="readonly", width=38).pack(side=tk.LEFT)
        add_help("How node and file boxes look on the Files/Nodes canvas when you zoom far out.")
        lod_auto_var = tk.BooleanVar(value=lod_auto(self.settings))
        tk.Checkbutton(
            cur[0],
            text="Only when boxes would overlap (otherwise they stay full)",
            variable=lod_auto_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(0, 4))

        # --- Zoom speed ---
        row = add_row("Wheel zoom speed:")
        zoom_labels = {k: label for k, label, _f in ZOOM_SPEED_CHOICES}
        zoom_var = tk.StringVar(value=zoom_labels.get(self.settings.get("zoom_speed", DEFAULT_ZOOM_SPEED), zoom_labels[DEFAULT_ZOOM_SPEED]))
        ttk.Combobox(row, textvariable=zoom_var, values=list(zoom_labels.values()), state="readonly", width=38).pack(side=tk.LEFT)
        add_help("How much one wheel notch zooms the Files/Nodes canvas.")

        row = add_row("Zoom around:")
        around_labels = dict(ZOOM_AROUND_CHOICES)
        around_var = tk.StringVar(
            value=around_labels.get(self.settings.get("zoom_around", DEFAULT_ZOOM_AROUND), around_labels[DEFAULT_ZOOM_AROUND])
        )
        ttk.Combobox(row, textvariable=around_var, values=list(around_labels.values()), state="readonly", width=38).pack(side=tk.LEFT)
        add_help("Which point stays still while you zoom: under the mouse, or the middle of the view.")

        row = add_row("Zoom feel:")
        feel_labels = dict(ZOOM_FEEL_CHOICES)
        feel_var = tk.StringVar(value=feel_labels[zoom_feel(self.settings)])
        ttk.Combobox(row, textvariable=feel_var, values=list(feel_labels.values()), state="readonly", width=44).pack(side=tk.LEFT)
        add_help(
            "Smooth glides to the new zoom (the boxes are flat shapes on the way, the real ones appear when it stops). Classic jumps a step per notch, as in earlier versions."
        )

        row = add_row("While zooming, boxes:")
        style_labels = dict(ZOOM_STYLE_CHOICES)
        style_var = tk.StringVar(
            value=style_labels.get(self.settings.get("zoom_style", DEFAULT_ZOOM_STYLE), style_labels[DEFAULT_ZOOM_STYLE])
        )
        ttk.Combobox(row, textvariable=style_var, values=list(style_labels.values()), state="readonly", width=44).pack(side=tk.LEFT)
        add_help(
            "With many nodes, resizing every box on every wheel notch looks busy and is slow. Stand-ins (flat boxes with the name) scale smoothly, then the real boxes appear when you stop."
        )

        section("General")
        # --- Order number already used ---
        row = add_row("Order number taken:")
        conflict_labels = dict((k, v) for k, v in ORDER_CONFLICT_CHOICES)
        conflict_var = tk.StringVar(value=conflict_labels.get(self.settings.get("order_conflict", "take"), conflict_labels["take"]))
        ttk.Combobox(row, textvariable=conflict_var, values=[v for _k, v in ORDER_CONFLICT_CHOICES], state="readonly", width=38).pack(
            side=tk.LEFT
        )
        add_help("What happens when you give a node a number another node already has.")

        timings_var = tk.BooleanVar(value=bool(self.settings.get("print_timings", False)))
        tk.Checkbutton(
            cur[0],
            text="Print timings in the terminal",
            variable=timings_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))
        add_help(
            "For finding what is slow: start Blockliner from a terminal and it prints how long loading and drawing take, "
            "and where the program is if the window stops answering for 3 seconds."
        )

        tour_var = tk.BooleanVar(value=not self.settings.get("tour_done", False))
        tk.Checkbutton(
            cur[0],
            text="Show the guided tour at next start",
            variable=tour_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))
        tk.Button(
            cur[0],
            text="Start the tour now",
            command=lambda: (dialog.destroy(), self.after(150, self.start_tour)),
            bg="#3a3a3a",
            fg=DARK_FG,
            relief=tk.FLAT,
            cursor="hand2",
            font=("Segoe UI", 9),
            padx=10,
        ).pack(anchor="w", pady=(4, 0))

        # --- Scroll mode ---
        row = add_row("Scroll mode:")
        scroll_labels = dict(SCROLL_MODE_CHOICES)
        scroll_var = tk.StringVar(value=scroll_labels[normalize_mode(self.settings.get("scroll_mode", "smooth"))])
        ttk.Combobox(row, textvariable=scroll_var, values=[v for _k, v in SCROLL_MODE_CHOICES], state="readonly", width=38).pack(
            side=tk.LEFT
        )
        add_help("Smooth scrolls continuously; Rigid snaps to the next block/node with each wheel step.")

        # --- Zooming the blocks ---
        row = add_row("Zoom the blocks:")
        wheel_labels = dict(block_zoom.WHEEL_CHOICES)
        wheel_var = tk.StringVar(value=wheel_labels[block_zoom.normalize_wheel(self.settings.get("block_zoom_wheel"))])
        ttk.Combobox(row, textvariable=wheel_var, values=[v for _k, v in block_zoom.WHEEL_CHOICES], state="readonly", width=38).pack(
            side=tk.LEFT
        )
        add_help("Which mouse-wheel turn zooms the blocks in the Blocks layer (60% to 200%).")

        # --- Picking several blocks ---
        row = add_row("Picking blocks:")
        select_labels = dict(SELECT_MODE_CHOICES)
        select_var = tk.StringVar(value=select_labels[normalize_select_mode(self.settings.get("block_select_mode"))])
        ttk.Combobox(row, textvariable=select_var, values=[v for _k, v in SELECT_MODE_CHOICES], state="readonly", width=38).pack(
            side=tk.LEFT
        )
        add_help("How you pick several blocks to group into a node. Ctrl+click always toggles one block.")

        section("Files")
        # --- Where node data is saved ---
        row = add_row("Node data saved in:")
        save_labels = dict(SAVE_FORMAT_CHOICES)
        save_var = tk.StringVar(value=save_labels[normalize_save_format(self.settings.get("save_format"))])
        ttk.Combobox(row, textvariable=save_var, values=[v for _k, v in SAVE_FORMAT_CHOICES], state="readonly", width=38).pack(side=tk.LEFT)
        add_help(
            "Exported code always has node start/end markers. Node names, order and layout go in a separate .blockliner.json file, or inside the code file."
        )

        row = add_row("Open / save windows:")
        window_labels = dict(ui_filepicker.CHOICES)
        windows_var = tk.StringVar(value=window_labels.get(self.settings.get("file_windows"), window_labels["auto"]))
        ttk.Combobox(row, textvariable=windows_var, values=list(window_labels.values()), state="readonly", width=38).pack(side=tk.LEFT)

        row = add_row("Recovery copy every (seconds):")
        auto_var = tk.StringVar(value=str(autosave.seconds(self.settings)))
        ttk.Spinbox(row, from_=0, to=autosave.MAX_SECONDS, increment=30, textvariable=auto_var, width=8).pack(side=tk.LEFT)
        add_help(
            "Blockliner keeps a copy of unsaved projects and offers it back if it ever closes unexpectedly. 0 turns this off. It never replaces your own file."
        )

        row = add_row("Linked files:")
        fs_labels = (
            ("auto", "Write edits automatically after a pause"),
            ("manual", "Write only when I choose File > Save to Linked Files"),
        )
        fs_var = tk.StringVar(value=dict(fs_labels).get(self.settings.get("follow_sync_mode"), fs_labels[0][1]))
        ttk.Combobox(row, textvariable=fs_var, values=[v for _k, v in fs_labels], state="readonly", width=44).pack(side=tk.LEFT)
        row = add_row("Pause before writing (seconds):")
        fs_sec_var = tk.StringVar(value=str(self.settings.get("follow_sync_seconds", 0.6)))
        ttk.Spinbox(row, from_=0.1, to=300, increment=0.5, textvariable=fs_sec_var, width=8).pack(side=tk.LEFT)
        add_help(
            "Only for File > Link a Folder with \"write edits back\" on. Automatic: an edit goes into the file this long after your last change. Manual: edits wait until you choose File > Save to Linked Files."
        )

        row = add_row("Name shown to teammates:")
        presence_name_var = tk.StringVar(value=self.settings.get("presence_name", ""))
        ttk.Entry(row, textvariable=presence_name_var, width=16).pack(side=tk.LEFT)
        add_help(
            "Used by the \"Who is editing\" extension (switch it on in the extension manager). While a folder is linked it writes a small file in <folder>/.blockliner/presence/ (kept out of git) saying which node you have open and which you are editing, and shows the others' on the node boxes. Needs a shared or synced folder."
        )

        row = add_row("Clean project undo (seconds):")
        undo_var = tk.StringVar(value=str(clean_undo.undo_seconds(self.settings)))
        ttk.Spinbox(row, from_=0, to=clean_undo.MAX_SECONDS, increment=30, textvariable=undo_var, width=8).pack(side=tk.LEFT)
        add_help("After File > Clean Project the old project stays in memory this long so you can undo. 0 = no undo.")

        section("Code panel")
        # --- Code panel -> blocks sync ---
        row = add_row("Code \u2192 blocks sync:")
        sync_labels = dict(SYNC_MODE_CHOICES)
        sync_var = tk.StringVar(value=sync_labels[normalize_sync_mode(self.settings.get("code_sync_mode"))])
        ttk.Combobox(row, textvariable=sync_var, values=[v for _k, v in SYNC_MODE_CHOICES], state="readonly", width=38).pack(side=tk.LEFT)
        add_help("When edits typed in the code panel (right side) become blocks.")
        sync_confirm_var = tk.BooleanVar(value=bool(self.settings.get("code_sync_confirm", True)))
        tk.Checkbutton(
            cur[0],
            text="Ask before code edits replace or remove blocks",
            variable=sync_confirm_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))

        line_check_var = tk.BooleanVar(value=bool(self.settings.get("line_check", True)))
        tk.Checkbutton(
            cur[0],
            text="Mark lines in the code panel (known, probable typo, raw code)",
            variable=line_check_var,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(5, 0))
        row = add_row("Typo sensitivity (%):")
        typo_var = tk.StringVar(value=str(int(self.typo_threshold() * 100)))
        ttk.Spinbox(row, from_=50, to=95, increment=5, textvariable=typo_var, width=8).pack(side=tk.LEFT)
        add_help("How close a name must be to a known one before it is called a typo. Higher = fewer, surer warnings.")

        section("Shortcuts")
        # --- Layer shortcuts ---
        tk.Label(cur[0], text="Layer shortcuts", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold"), anchor="w").pack(
            fill=tk.X, pady=(14, 2)
        )
        key_vars = {}
        key_buttons = {}
        current_binds = self.get_keybinds()

        def start_capture(action):
            btn = key_buttons[action]
            btn.config(text="Press keys\u2026 (Esc cancels)")
            btn.focus_set()

            def on_key(ev):
                if ev.keysym == "Escape":
                    btn.config(text=keybind_label(key_vars[action].get()))
                else:
                    seq = keybind_from_event(ev)
                    if seq is None:
                        return "break"  # modifier alone / plain letter: keep waiting
                    clash = [a for a, v in key_vars.items() if a != action and v.get() == seq]
                    if clash:
                        messagebox.showwarning("Shortcuts", "That shortcut is already used by another action.", parent=dialog)
                        btn.config(text=keybind_label(key_vars[action].get()))
                    else:
                        # Saves the moment the keys are set, like a game's keybind screen.
                        key_vars[action].set(seq)
                        btn.config(text=keybind_label(seq))
                        self.settings["keybinds"] = {a: v.get() for a, v in key_vars.items()}
                        self.apply_keybinds()
                        self.save_app_settings()
                btn.unbind("<KeyPress>")
                return "break"

            btn.bind("<KeyPress>", on_key)

        for action, label in KEYBIND_ACTIONS:
            row = add_row(label + ":")
            key_vars[action] = tk.StringVar(value=current_binds[action])
            btn = tk.Button(
                row,
                text=keybind_label(key_vars[action].get()),
                width=22,
                bg=DARK_BG,
                fg=DARK_FG,
                relief=tk.FLAT,
                cursor="hand2",
                highlightthickness=1,
                highlightbackground=DARK_BORDER,
                command=lambda a=action: start_capture(a),
            )
            btn.pack(side=tk.LEFT, ipady=2)
            key_buttons[action] = btn
        add_help(
            "Click a shortcut, then press the new keys (a combo like Ctrl+Alt+K works too). It saves right away. Plain letters aren't allowed; arrows and F-keys are, and they pause while you type in a text box."
        )

        section("AI")

        def open_over_settings(make):
            """Open a window on top of this dialog (which holds the input grab) and come back to it afterwards."""
            child = make()
            if child is not None and child.winfo_exists():
                safe_grab_set(child)
                dialog.wait_window(child)
                if dialog.winfo_exists():
                    safe_grab_set(dialog)

        from ui_aisettings import build_ai_page

        ai_apply = build_ai_page(self, cur[0], add_row, add_help, open_over_settings)

        section("Help")
        tk.Label(cur[0], text="How Blockliner works", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold"), anchor="w").pack(
            fill=tk.X, pady=(14, 2)
        )
        add_help(
            "Blockliner sits on top of your source code: a file holds nodes, a node holds blocks, and a block is one line of code. "
            "The layers (Files, Nodes, Blocks, Code) are different views of the same code, and in a linked folder they edit your real files."
        )

        def leave_for_tour():
            dialog.destroy()  # the tour draws over the main window, which Settings holds the input grab on
            self.after(100, self.start_tour)

        for text, make in (
            ("How is a project built?", self.show_structure_help),
            ("Take the tour (closes Settings)", None),
            ("About Blockliner", self.show_about),
            ("Self-check (is this build working?)", self.show_self_check),
        ):
            tk.Button(
                cur[0],
                text=text,
                command=(lambda m=make: open_over_settings(m)) if make else leave_for_tour,
                bg=DARK_BG,
                fg=DARK_FG,
                relief=tk.FLAT,
                cursor="hand2",
                anchor="w",
                padx=12,
                pady=4,
                font=("Segoe UI", 10),
            ).pack(fill=tk.X, pady=2)
        add_help("These are also in the Help menu and the command palette (Ctrl+Shift+P).")

        # --- Save / Cancel ---
        btn_frame = tk.Frame(dialog, bg=DARK_PANEL)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=(0, 20))
        # Body is packed after the buttons so Save & Close can never be
        # squeezed out when the content grows or the screen is small.
        side = tk.Frame(dialog, bg=DARK_BG, width=150)
        side.pack(side=tk.LEFT, fill=tk.Y, pady=15, padx=(15, 0))
        side.pack_propagate(False)
        side_buttons = {}

        def show_section(name):
            for n, sec in sections.items():
                sec.pack_forget()
                side_buttons[n].configure(bg=DARK_HOVER if n == name else DARK_BG, fg="#ffffff" if n == name else DARK_FG)
            sections[name].pack(fill=tk.BOTH, expand=True)
            self._settings_section = name
            body_canvas.yview_moveto(0)

        for name in SETTINGS_SECTION_ORDER:
            if name in sections:
                b = tk.Button(
                    side,
                    text=name,
                    anchor="w",
                    relief=tk.FLAT,
                    cursor="hand2",
                    bd=0,
                    padx=12,
                    pady=6,
                    bg=DARK_BG,
                    fg=DARK_FG,
                    activebackground=DARK_HOVER,
                    activeforeground="#ffffff",
                    font=("Segoe UI", 10),
                    command=lambda n=name: show_section(n),
                )
                b.pack(fill=tk.X)
                side_buttons[name] = b
        body_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_holder.pack(fill=tk.BOTH, expand=True, padx=20, pady=15)
        first = getattr(self, "_settings_section", None)
        show_section(first if first in sections else SETTINGS_SECTION_ORDER[0])
        h = min(620, dialog.winfo_screenheight() - 80)
        dialog.geometry(f"700x{h}+{(dialog.winfo_screenwidth() - 700) // 2}+{max(0, (dialog.winfo_screenheight() - h) // 2 - 20)}")

        def on_save_close():
            why = ai_apply()
            if why:
                messagebox.showwarning("AI settings", why, parent=dialog)
                return
            chosen = [v.get() for v in key_vars.values() if v.get()]
            if len(chosen) != len(set(chosen)):
                messagebox.showwarning("Shortcuts", "Two layers can't share the same shortcut.")
                return
            self.settings["keybinds"] = {a: v.get() for a, v in key_vars.items()}
            self.apply_keybinds()
            self.settings["default_language"] = lang_var.get()
            self.settings["python_command"] = python_cmd_var.get().strip() or "python3"
            self.settings["auto_install_deps"] = next((k for k, v in install_labels.items() if v == install_var.get()), "ask")
            self.settings["cpp_compiler"] = cpp_var.get().strip() or "g++"
            self.settings["terminal_command"] = terminal_var.get().strip() or "gnome-terminal --"
            self.settings["confirm_delete"] = confirm_var.get()
            self.settings["show_notifications"] = notify_var.get()
            self.settings["animate_blocks"] = animate_var.get()
            self.settings["look"] = next((k for k, v in block_look.CHOICES if v == look_var.get()), block_look.DEFAULT)
            look_changed = self.settings["look"] != block_look.current
            block_look.configure(self.settings["look"])
            self.settings["live_search"] = bool(live_search_var.get())
            self.settings["tour_done"] = not tour_var.get()
            self.settings["show_coords"] = bool(coords_var.get())
            self.settings["lod_mode"] = next((k for k, v in LOD_MODE_CHOICES if v == lod_var.get()), "names")
            self.settings["lod_hide_details"] = self.settings["lod_mode"] != "details"
            self.settings["lod_auto"] = bool(lod_auto_var.get())
            self.settings["order_conflict"] = next((k for k, v in ORDER_CONFLICT_CHOICES if v == conflict_var.get()), "take")
            self.settings["scroll_mode"] = next((k for k, v in SCROLL_MODE_CHOICES if v == scroll_var.get()), "smooth")
            self.settings["block_zoom_wheel"] = next((k for k, v in block_zoom.WHEEL_CHOICES if v == wheel_var.get()), "ctrl")
            self.settings["block_select_mode"] = next((k for k, v in SELECT_MODE_CHOICES if v == select_var.get()), "shift")
            self.settings["save_format"] = next((k for k, v in SAVE_FORMAT_CHOICES if v == save_var.get()), "sidecar")
            self.settings["code_sync_mode"] = next((k for k, v in SYNC_MODE_CHOICES if v == sync_var.get()), "line")
            self.settings["code_sync_confirm"] = bool(sync_confirm_var.get())
            self.settings["zoom_speed"] = next((k for k, label, _f in ZOOM_SPEED_CHOICES if label == zoom_var.get()), DEFAULT_ZOOM_SPEED)
            self.settings["presence_name"] = presence_name_var.get().strip()
            self.settings["file_windows"] = next((k for k, v in ui_filepicker.CHOICES if v == windows_var.get()), "auto")
            ui_filepicker.configure(self.settings["file_windows"])
            self.settings["print_timings"] = bool(timings_var.get())
            perf_log.on = self.settings["print_timings"] or bool(os.environ.get("BLOCKLINER_TIMING"))
            if perf_log.on:
                perf_log.install(self)
            self.settings["follow_sync_mode"] = next((k for k, v in fs_labels if v == fs_var.get()), "auto")
            try:
                self.settings["follow_sync_seconds"] = max(0.1, min(300.0, float(fs_sec_var.get())))
            except ValueError:
                pass
            self.settings["autosave_seconds"] = autosave.seconds({"autosave_seconds": auto_var.get()})
            self.settings["clean_undo_seconds"] = clean_undo.undo_seconds({"clean_undo_seconds": undo_var.get()})
            self.settings["line_check"] = bool(line_check_var.get())
            try:
                self.settings["typo_sensitivity"] = max(50, min(95, int(typo_var.get())))
            except ValueError:
                pass
            self.schedule_line_check(0)
            self.settings["zoom_feel"] = next((k for k, label in ZOOM_FEEL_CHOICES if label == feel_var.get()), DEFAULT_ZOOM_FEEL)
            self.settings["zoom_style"] = next((k for k, label in ZOOM_STYLE_CHOICES if label == style_var.get()), DEFAULT_ZOOM_STYLE)
            self.settings["zoom_around"] = next((k for k, label in ZOOM_AROUND_CHOICES if label == around_var.get()), DEFAULT_ZOOM_AROUND)
            self.save_app_settings()
            dialog.destroy()
            if look_changed:
                self.refresh_palette()
                self.refresh_workspace()
            if self.canvas_layer_active():
                self.apply_zoom()  # a new zoomed-out look shows at once
            else:
                self.redraw_grid()

        def on_cancel():
            dialog.destroy()

        tk.Button(
            btn_frame,
            text="\U0001f4be Save & Close",
            bg="#4ec9b0",
            fg="#000000",
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            cursor="hand2",
            command=on_save_close,
            padx=15,
            pady=6,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            btn_frame,
            text="Cancel",
            bg="#888888",
            fg="white",
            font=("Segoe UI", 10),
            relief=tk.FLAT,
            cursor="hand2",
            command=on_cancel,
            padx=15,
            pady=6,
        ).pack(side=tk.LEFT, padx=5)

        dialog.bind("<Escape>", lambda e: on_cancel())
