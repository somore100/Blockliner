# Blockliner: ui_codegen.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Code generation, project save/load, export and run."""

import tkinter as tk
from tkinter import messagebox
import ui_filepicker as filedialog
import os
import json
import subprocess
from nodes_model import make_node, skipped_names, sorted_function_nodes, strip_skipped_calls
import portable
import project_file
import doc_types
import code_autoclose
import export_helpers
import safe_write
from ui_common import (
    FOLLOW_EXTENSIONS,
    BLOCKLINER_SAVES_PATH,
    LANGUAGE_EXTENSIONS,
    DARK_ACCENT,
    DARK_BG,
    DARK_BORDER,
    DARK_FG,
    DARK_HOVER,
    DARK_PANEL,
    get_block_attr,
    safe_grab_set,
)


class CodegenMixin:
    def collect_tab_blocks(self, tab):
        """All blocks across every node in the given tab, concatenated
        in node order - including blocks nested inside a class node's
        child_nodes, since a class node's own `blocks` is always empty
        by construction (see make_node/build_initial_nodes_for_language).
        Pulled out of all_tab_blocks_concatenated() so the Files-layer
        code view can generate code for a tab other than the active
        one."""
        nodes = tab.get("nodes")
        if not nodes:
            return None

        # Execution order: blocks are concatenated in each function
        # node's order number (see sorted_function_nodes), not raw
        # tree position. Class/category nodes have empty blocks by
        # construction, so only function nodes contribute anyway.
        combined = []
        skipped = skipped_names(nodes)
        lang = tab.get("language") or getattr(self, "current_language", "python")
        for node in sorted_function_nodes(nodes):
            combined.extend(self._node_blocks_for_gen(node, skipped, lang))
        return combined

    def _comment_out(self, code, lang):
        """Code as comment lines with a DOUBLE comment marker ("## x = 1"),
        so a skipped node stays readable but never runs."""
        tok = self.get_comment_token(lang) or "#"
        out = []
        for line in code.rstrip("\n").splitlines():
            if isinstance(tok, (list, tuple)):
                out.append(f"{tok[0]} skipped: {line} {tok[1]}" if line.strip() else "")
            else:
                out.append(f"{tok}{tok} {line}".rstrip())
        return "\n".join(out) + "\n" if out else ""

    def _node_blocks_for_gen(self, node, skipped, lang):
        """The blocks that go into generated code for one node. Normally its
        own; a SKIPPED node becomes its code as ## comments, and a call to a
        skipped node (in any other node) becomes that call as a ## comment.
        Nothing stored is changed - these are copies."""
        blocks = self._node_blocks_plain(node, skipped, lang)
        width = node.get("indent")
        raw_id = self.get_raw_code_block_id(lang) if width and blocks else None
        if raw_id is None:
            return blocks
        text = "".join(self.render_block_list(blocks, lang))
        pad = " " * width
        text = "".join((pad + ln if ln.strip() else ln) for ln in text.splitlines(keepends=True))
        return [(raw_id, {"code": text[:-1] if text.endswith("\n") else text})]

    def _node_blocks_plain(self, node, skipped, lang):
        """_node_blocks_for_gen without a method's class indent."""
        blocks = node.get("blocks", [])
        if not skipped:
            return blocks
        raw_id = self.get_raw_code_block_id(lang)
        if node.get("skipped"):
            if raw_id is None:
                return []
            text = self._comment_out("".join(self.render_block_list(blocks, lang)), lang)
            return [(raw_id, {"code": text.rstrip("\n"), "_skip_comment": True})] if text else []
        if raw_id is None:
            return strip_skipped_calls(blocks, skipped)
        return strip_skipped_calls(
            blocks,
            skipped,
            replace=lambda entry: (
                raw_id,
                {"code": self._comment_out("".join(self.render_block_list([entry], lang)), lang).rstrip("\n"), "_skip_comment": True},
            ),
        )

    def all_tab_blocks_concatenated(self):
        """All blocks across every node in the active tab, concatenated
        in node order - including blocks nested inside a class node's
        child_nodes, since a class node's own `blocks` is always empty
        by construction (see make_node/build_initial_nodes_for_language).
        This is what gets exported/rendered - a node is purely an
        organizational grouping (Phase B), so splitting the same
        blocks across nodes must produce identical total output to
        today's single flat list. Falls back to self.project_blocks if
        (for whatever reason) the active tab has no nodes yet."""
        if not getattr(self, "tabs", None):
            return self.project_blocks
        tab = self.tabs[self.active_tab_index]
        blocks = self.collect_tab_blocks(tab)
        return blocks if blocks is not None else self.project_blocks

    def get_wrapping_class_name(self, tab, lang):
        """The name of the active tab's top-level class node, if it has
        one (e.g. the auto-created C#/Java entry-point wrapper) - falls
        back to a sensible default if not found, so renaming or a
        missing class node never breaks codegen."""
        for node in tab.get("nodes", []):
            if node.get("kind") == "class":
                return node["name"]
        return "Program" if lang == "csharp" else "Main"

    def generate_code_for_node(self, node, lang):
        """Pure: generate code for just this one node's own blocks - no
        concatenation with sibling nodes, and deliberately none of
        generate_code_for_tab's C++/C#/Java wrapper boilerplate
        (#include, class Program {, int main() {, closing braces),
        since that wrapping is a tab-level concern with no block of
        its own behind it. A node's own generated code is exactly its
        blocks rendered flat - per the standing B1/C1 decision that a
        top-level node IS the function, so nothing here wraps it in a
        def/function header either. Used by the Nodes-layer per-node
        'View Code' toggle so each node's view is genuinely just that
        node's blocks, round-trippable through the reverse-matcher
        without it ever seeing wrapper text it was never meant to
        parse. Class/category nodes always have empty `blocks` by
        construction (see make_node) so this naturally returns ''
        for them - callers should skip rendering an editable widget
        for those kinds rather than show a pointless empty box."""
        code = ""
        for block_code in self.render_block_list(node.get("blocks", []), lang):
            code += block_code
        return code

    # ---- generated code, kept while nothing it depends on changes ----------------------
    # Every redraw (selecting or moving a node, scrolling the Nodes layer) used to render all blocks again, two or three
    # times. The key holds everything the code is made from: the language, which block pack is loaded (a counter that
    # goes up on every load), the tab's nodes and imports written out in full. Any edit changes the nodes, so it can
    # never return old code; it only saves the work when nothing changed.
    CODE_CACHE_SIZE = 6

    def blocks_changed(self):
        """The loaded blocks (pack or custom blocks) changed: generated code made with the old ones is not reused."""
        self._blocks_epoch = self.__dict__.get("_blocks_epoch", 0) + 1

    def _code_key(self, tab, lang):
        nodes = tab.get("nodes") if isinstance(tab, dict) else None
        if not nodes or lang != getattr(self, "current_language", None):
            return None  # only kept for the language whose blocks are loaded right now
        return (lang, self.__dict__.get("_blocks_epoch", 0), repr(nodes), repr(tab.get("imports")))

    def _code_cache(self, key, make):
        if key is None:
            return make()
        cache = self.__dict__.setdefault("_code_cache_store", {})
        hit = cache.get(key)
        if hit is None:
            hit = cache[key] = make()
            while len(cache) > self.CODE_CACHE_SIZE:
                cache.pop(next(iter(cache)))
        return hit

    def generate_code_for_tab(self, tab, lang=None):
        """Pure: the full code string for a given tab (see _generate_code_for_tab); reused while nothing changed."""
        if lang is None:
            lang = tab["language"]
        key = self._code_key(tab, lang)
        return self._code_cache(key and ("code",) + key, lambda: self._generate_code_for_tab(tab, lang))

    def _generate_code_for_tab(self, tab, lang=None):
        """Pure: generate the full code string for a given tab,
        independent of which tab is currently active. update_generated_code()
        is a thin wrapper around this for the active tab (writing the
        result into self.code_text); the Files-layer 'View Code' toggle
        calls this directly per tab. `lang` defaults to the tab's own
        stored language rather than self.lang_var, since a non-active
        tab's language may differ from whatever the dropdown currently
        shows."""
        if lang is None:
            lang = tab["language"]
        code = ""
        all_blocks = self.collect_tab_blocks(tab)
        if all_blocks is None:
            all_blocks = self.project_blocks if getattr(self, "tabs", None) and tab is self.tabs[self.active_tab_index] else []

        import_lines = self.import_head_lines(tab, lang) if tab is not None and hasattr(self, "import_head_lines") else []
        if import_lines:
            code += "\n".join(import_lines) + "\n\n"

        if lang == "cpp":
            has_iostream = any(
                get_block_attr(self.blocks.get(bid), "block_id") == "include_cpp" for bid, _ in self.iter_all_blocks_recursive(all_blocks)
            )
            if not has_iostream:
                code += "#include <iostream>\n"
                code += "using namespace std;\n\n"
            code += "int main() {\n"
        elif lang == "csharp":
            class_name = self.get_wrapping_class_name(tab, lang)
            code += f"class {class_name}\n{{\n    static void Main(string[] args)\n    {{\n"
        elif lang == "java":
            class_name = self.get_wrapping_class_name(tab, lang)
            code += f"public class {class_name} {{\n    public static void main(String[] args) {{\n"

        for block_code in self.render_block_list(all_blocks, lang):
            if lang == "cpp":
                block_code = "    " + block_code.replace("\n", "\n    ").rstrip() + "\n"
            elif lang in ("csharp", "java"):
                block_code = "        " + block_code.replace("\n", "\n        ").rstrip() + "\n"
            code += block_code

        if lang == "cpp":
            code += "    return 0;\n}\n"
        elif lang in ("csharp", "java"):
            code += "    }\n}\n"

        return code

    WRAPPER_INDENT = {"cpp": "    ", "csharp": "        ", "java": "        "}
    WRAPPER_TAIL = {"cpp": "    return 0;\n}\n", "csharp": "    }\n}\n", "java": "    }\n}\n"}

    def get_comment_token(self, lang):
        """The language pack's comment_token (cached; None -> '#')."""
        cache = self.__dict__.setdefault("_comment_tokens", {})
        if lang not in cache:
            from engine.loader import load_language_pack

            try:
                manifest, _ = load_language_pack(os.path.join(self.languages_path, lang), verbose=False)
            except Exception:
                manifest = None
            cache[lang] = (manifest or {}).get("comment_token")
        return cache[lang]

    def generate_portable_for_tab(self, tab, lang=None, embed_meta=True):
        """The portable form of a tab's code: exactly generate_code_for_tab's
        output plus node marker lines around each function node (in
        execution order) and the optional metadata block at the end.
        portable.strip_portable() of it is the plain code again."""
        if lang is None:
            lang = tab["language"]
        nodes = tab.get("nodes")
        if not nodes:
            return self.generate_code_for_tab(tab, lang)
        key = self._code_key(tab, lang)
        if key is not None:
            # repr: a comment token can be a list (["<!--", "-->"] for HTML, Markdown, Text), which is not hashable
            key = ("portable", repr((bool(embed_meta), tab.get("active_node_id"), self.get_comment_token(lang)))) + key
        return self._code_cache(key, lambda: self._generate_portable_for_tab(tab, lang, embed_meta))

    def _generate_portable_for_tab(self, tab, lang, embed_meta):
        nodes = tab.get("nodes")
        clean = self.generate_code_for_tab(tab, lang)
        indent = self.WRAPPER_INDENT.get(lang, "")
        token = self.get_comment_token(lang)

        chunks, hashes = self._portable_chunks(nodes, lang, indent, token)

        # head/tail = the wrapper text generate_code_for_tab puts around the
        # bodies; verified, so a mismatch can only ever mean "stay plain".
        body = "".join(c[1] for c in chunks)
        tail = self.WRAPPER_TAIL.get(lang, "")
        if not (clean.endswith(body + tail) and len(clean) >= len(body) + len(tail)):
            return clean
        head = clean[: len(clean) - len(body) - len(tail)]
        meta_block = ""
        if embed_meta:
            meta = portable.build_metadata(nodes, lang, tab.get("active_node_id"), hashes)
            meta_block = portable.render_meta_block(meta, token)
        return portable.assemble(head, chunks, tail, meta_block)

    def _portable_chunks(self, nodes, lang, indent, token):
        """([(start marker, code, end marker, indent)], {node id: code_hash}) in execution order. The hash is of the
        code as a reader sees it between the markers (wrapper indent removed)."""
        chunks, hashes = [], {}
        skipped = skipped_names(nodes)
        for node in sorted_function_nodes(nodes):
            code = ""
            for block_code in self.render_block_list(self._node_blocks_for_gen(node, skipped, lang), lang):
                if indent:
                    block_code = indent + block_code.replace("\n", "\n" + indent).rstrip() + "\n"
                code += block_code
            start, end = portable.node_marker_lines(node["id"], token)
            chunks.append((start, code, end, indent))
            hashes[node["id"]] = portable.code_hash(portable.dedent_code(code, indent))
        return chunks, hashes

    def node_hashes_for_tab(self, tab, lang):
        return self._portable_chunks(tab.get("nodes") or [], lang, self.WRAPPER_INDENT.get(lang, ""), self.get_comment_token(lang))[1]

    # --- code panel options: safe mode + show markers ---------------------

    def build_code_options_row(self, title_row, lang_row):
        """Hide button and line count in the title row; Sync and an Options
        menu right of the language picker, or on a row of their own when the
        panel is too narrow for both (_reflow_code_tools)."""
        self.safe_mode_var = tk.BooleanVar(value=bool(self.settings.get("safe_mode", True)))
        self.show_markers_var = tk.BooleanVar(value=bool(self.settings.get("show_markers", True)))
        self.autoclose_var = tk.BooleanVar(value=self.autoclose_setting())
        # The three checkboxes live in the menu so a narrow panel never clips them.
        flat = dict(
            bg=DARK_PANEL,
            fg=DARK_FG,
            relief=tk.FLAT,
            font=("Segoe UI", 8),
            cursor="hand2",
            activebackground=DARK_HOVER,
            activeforeground=DARK_FG,
        )
        tk.Button(title_row, text="\u2715", command=self.toggle_code_panel, **flat).pack(side=tk.RIGHT, padx=(2, 8))
        self.code_full_btn = tk.Button(title_row, text="\u26f6", command=self.toggle_code_fullscreen, **flat)
        self.code_full_btn.pack(side=tk.RIGHT, padx=2)
        self.line_count_label.pack(side=tk.RIGHT, padx=5)
        tools = tk.Frame(lang_row.master, bg=DARK_PANEL)
        tk.Button(tools, text="\U0001f504 Sync", command=self.sync_code_now, **flat).pack(side=tk.RIGHT, padx=2)
        self.eye_btn = tk.Button(tools, text="\U0001f3af", command=self.toggle_eyedropper, **flat)
        self.eye_btn.default_bg, self.eye_btn.default_fg = flat["bg"], flat["fg"]
        self.eye_btn.pack(side=tk.RIGHT, padx=2)
        options = tk.Menubutton(tools, text="\u22ef Options", **flat)
        menu = tk.Menu(options, tearoff=0, bg=DARK_PANEL, fg=DARK_FG, activebackground=DARK_HOVER, selectcolor=DARK_ACCENT)
        for text, var, cmd in (
            ("Show markers", self.show_markers_var, self.on_show_markers_toggle),
            ("Safe mode", self.safe_mode_var, self.on_safe_mode_toggle),
            ("Auto-close ( [ { \" '", self.autoclose_var, self.on_autoclose_toggle),
        ):
            menu.add_checkbutton(label=text, variable=var, command=cmd)
        options.config(menu=menu)
        options.pack(side=tk.RIGHT, padx=2)
        self._code_lang_row, self._code_tools, self._code_tools_inline = lang_row, tools, None
        lang_row.bind("<Configure>", self._reflow_code_tools, add="+")
        self._reflow_code_tools()

    def _reflow_code_tools(self, _event=None):
        row, tools = self._code_lang_row, self._code_tools
        need = sum(w.winfo_reqwidth() + 10 for w in row.pack_slaves() if w is not tools) + tools.winfo_reqwidth()
        inline = row.winfo_width() >= need
        if inline == self._code_tools_inline:
            return
        self._code_tools_inline = inline
        tools.pack_forget()
        if inline:
            tools.pack(in_=row, side=tk.RIGHT)
        else:
            tools.pack(fill=tk.X, padx=10, after=row)

    def autoclose_setting(self):
        return bool(self.settings.get("code_autoclose", True))

    def on_autoclose_toggle(self):
        self.settings["code_autoclose"] = bool(self.autoclose_var.get())
        self.save_app_settings()

    def attach_autoclose(self, text_widget):
        """Give any code Text widget the bracket/quote auto-closing."""
        code_autoclose.install(text_widget, self.autoclose_setting)

    def on_safe_mode_toggle(self):
        self.settings["safe_mode"] = bool(self.safe_mode_var.get())
        self.save_app_settings()

    def on_show_markers_toggle(self):
        self.settings["show_markers"] = bool(self.show_markers_var.get())
        self.save_app_settings()
        self.update_generated_code()

    def show_markers_setting(self):
        return bool(self.settings.get("show_markers", True))

    def safe_mode_setting(self):
        return bool(self.settings.get("safe_mode", True))

    # ---- full screen -------------------------------------------------------
    def toggle_code_fullscreen(self):
        """The code panel takes the whole window (the palette and workspace step aside); again, or Esc, puts them back."""
        if getattr(self, "_code_full", None):
            return self.exit_code_fullscreen()
        panels = self.panels
        self._code_full = {
            "palette": panels.is_visible("palette"),
            "workspace": panels.is_visible("workspace"),
            "width": panels.width("code"),
        }
        panels.hide("palette")
        panels.hide("workspace")
        self.update_idletasks()
        panels.set_width("code", max(panels.paned.winfo_width() - 4, 300))
        self.code_full_btn.config(text="\u2937")
        self.code_text.focus_set()

    def exit_code_fullscreen(self):
        was, self._code_full = getattr(self, "_code_full", None), None
        if not was:
            return
        self.code_full_btn.config(text="\u26f6")
        self.panels.set_width("code", was["width"])
        self.panels.set_visible("workspace", was["workspace"])
        self.panels.set_visible("palette", was["palette"])

    # ---- find in the code (Ctrl+F) -----------------------------------------
    MAX_FOUND = 5000

    def install_code_find(self):
        text = self.code_text
        text.tag_configure("find", background="#5c4b00")
        text.tag_configure("find_cur", background=DARK_ACCENT, foreground="#ffffff")
        bar = tk.Frame(self.right_panel, bg=DARK_PANEL)
        self.code_find_bar = bar
        self.find_var = tk.StringVar()
        self.find_case = tk.BooleanVar(value=False)
        entry = tk.Entry(bar, textvariable=self.find_var, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 4), pady=5, ipady=3)
        self.find_entry = entry
        self.find_count = tk.Label(bar, text="", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8), width=7)
        self.find_count.pack(side=tk.LEFT)
        flat = dict(bg=DARK_PANEL, fg=DARK_FG, relief=tk.FLAT, font=("Segoe UI", 9), cursor="hand2", activebackground=DARK_HOVER)
        tk.Button(bar, text="\u25b2", command=lambda: self.find_step(-1), **flat).pack(side=tk.LEFT)
        tk.Button(bar, text="\u25bc", command=lambda: self.find_step(1), **flat).pack(side=tk.LEFT)
        tk.Checkbutton(bar, text="Aa", variable=self.find_case, command=self.find_refresh, selectcolor=DARK_BG, **flat).pack(side=tk.LEFT)
        tk.Button(bar, text="\u2715", command=self.close_code_find, **flat).pack(side=tk.LEFT, padx=(0, 8))
        self.find_var.trace_add("write", lambda *_: self.find_refresh())
        entry.bind("<Return>", lambda e: (self.find_step(1), "break")[1])
        entry.bind("<Shift-Return>", lambda e: (self.find_step(-1), "break")[1])
        entry.bind("<Escape>", lambda e: (self.close_code_find(), "break")[1])
        for widget in (text, entry):
            for seq in ("<Control-f>", "<Control-F>"):
                widget.bind(seq, lambda e: (self.open_code_find(), "break")[1])
        text.bind("<Escape>", lambda e: self.exit_code_fullscreen() if getattr(self, "_code_full", None) else None, add="+")
        self._found = []
        self._found_at = -1

    def open_code_find(self):
        if not self.code_find_bar.winfo_ismapped():
            self.code_find_bar.pack(side=tk.BOTTOM, fill=tk.X, before=self.code_text)
        try:
            picked = self.code_text.get("sel.first", "sel.last")
        except tk.TclError:
            picked = ""
        if picked and "\n" not in picked:
            self.find_var.set(picked)
        self.find_entry.focus_set()
        self.find_entry.selection_range(0, tk.END)
        self.find_refresh()

    def close_code_find(self):
        self.code_find_bar.pack_forget()
        self.code_text.tag_remove("find", "1.0", tk.END)
        self.code_text.tag_remove("find_cur", "1.0", tk.END)
        self.code_text.focus_set()

    def find_refresh(self):
        """Mark every match; the first one at or after the cursor is the current one."""
        text, query = self.code_text, self.find_var.get()
        text.tag_remove("find", "1.0", tk.END)
        text.tag_remove("find_cur", "1.0", tk.END)
        self._found, self._found_at = [], -1
        if query:
            start = "1.0"
            while len(self._found) < self.MAX_FOUND:
                at = text.search(query, start, stopindex=tk.END, nocase=not self.find_case.get())
                if not at:
                    break
                end = f"{at}+{len(query)}c"
                self._found.append((at, end))
                text.tag_add("find", at, end)
                start = end
        if self._found:
            cursor = text.index(tk.INSERT)
            self._found_at = next((i for i, (a, _b) in enumerate(self._found) if text.compare(a, ">=", cursor)), 0) - 1
            self.find_step(1)
        else:
            self.find_count.config(text="0/0" if query else "")

    def find_step(self, delta):
        if not self._found:
            return
        text = self.code_text
        text.tag_remove("find_cur", "1.0", tk.END)
        self._found_at = (self._found_at + delta) % len(self._found)
        a, b = self._found[self._found_at]
        text.tag_add("find_cur", a, b)
        text.see(a)
        text.mark_set(tk.INSERT, a)
        self.find_count.config(text=f"{self._found_at + 1}/{len(self._found)}")

    def install_code_guard(self):
        """Route every edit of the code panel through a check: with safe mode
        on, anything that would change a node marker line (or the embedded
        metadata block) is refused. Blockliner's own regeneration bypasses it."""
        widget = self.code_text
        name = str(widget)
        orig = name + "_orig"
        widget.tk.call("rename", name, orig)
        self._code_internal = False

        def proxy(*args):
            editing = bool(args) and args[0] in ("insert", "delete", "replace") and not self._code_internal
            if editing and self.safe_mode_setting() and self.code_edit_blocked(orig, args):
                widget.bell()
                return ""
            if editing:
                self.confirm_first_code_edit()
            try:
                result = widget.tk.call((orig,) + args)
            except tk.TclError:
                # Tk's own bindings try things like "sel.first" or "edit undo"
                # inside a catch; an error escaping this Python command would
                # end the whole program, so it is swallowed here instead.
                return ""
            if editing:
                self.on_code_panel_edited(args)
            return result

        widget.tk.createcommand(name, proxy)

    def code_edit_blocked(self, orig, args):
        call = self.code_text.tk.call

        def idx(i):
            return call(orig, "index", i)

        # pasting/typing marker or metadata tags would duplicate structure
        new_text = args[2] if args[0] == "insert" and len(args) > 2 else (args[3] if args[0] == "replace" and len(args) > 3 else "")
        if isinstance(new_text, str) and (
            portable.NODE_MARKER_RE.search(new_text) or portable.META_START_TAG in new_text or portable.META_END_TAG in new_text
        ):
            return True
        text = call(orig, "get", "1.0", "end-1c")
        lines = text.split("\n")
        protected = portable.protected_line_numbers(lines)
        if not protected:
            return False

        def line_col(i):
            ln, col = str(idx(i)).split(".")
            return int(ln), int(col)

        if args[0] == "insert":
            ln, col = line_col(args[1])
            if ln in protected:
                return col > 0  # col 0 only pushes the marker down a line
            return False
        a = line_col(args[1])
        b = line_col(args[2]) if len(args) > 2 and args[2] not in ("",) else (a[0], a[1] + 1)
        if b < a:
            a, b = b, a
        if a == b:
            return False
        for ln in range(a[0], b[0] + 1):
            if ln not in protected:
                continue
            start = (ln, 0)
            end = (ln + 1, 0)  # the line plus its newline
            if a < end and b > start:
                return True
        # deleting just the newline in front of a marker line would glue it to code
        if b[1] == 0 and b[0] in protected and a[0] == b[0] - 1 and a[1] == len(lines[a[0] - 1]):
            return True
        return False

    def embed_meta_setting(self):
        """True when node data goes inside the code file (setting 'save_format')."""
        from ui_common import normalize_save_format

        return normalize_save_format(self.settings.get("save_format")) == "embedded"

    def nodes_from_portable_text(self, text, lang, sidecar_meta=None, sidecar_notes=()):
        """Nodes (with their code turned into blocks) from a portable file's text, for language `lang`.
        Returns (nodes, active_id, diagnostics). Shared by opening a file as a new tab and by re-reading a
        followed file (see ui_follow)."""
        wrapper = self.generate_code_for_tab({"language": lang, "nodes": []}, lang)
        nodes, active, diagnostics = portable.rebuild_nodes(
            text, lang, self.WRAPPER_INDENT.get(lang, ""), wrapper, meta_override=sidecar_meta, token=self.get_comment_token(lang)
        )
        diagnostics = list(sidecar_notes) + diagnostics

        can_import = self.get_raw_code_block_id(lang) is not None
        if not can_import:
            diagnostics.append(f"no Raw Code block for '{lang}' - node code could not be turned into blocks")

        codes = {}

        def collect(level):
            for node in level:
                codes[node["id"]] = node.get("code", "")
                collect(node["child_nodes"])

        collect(nodes)

        def fill(level):
            for node in level:
                code = node.pop("code", "")
                if can_import and code.strip():
                    node["blocks"] = self.import_code_to_blocks(code)[0]
                fill(node["child_nodes"])

        fill(nodes)
        self.reconcile_imported_ui_nodes(nodes, codes)

        return nodes, active, diagnostics

    def load_portable_text(self, text, title="Imported", sidecar_text=None, language=None):
        """Open a portable file's text as a NEW tab: nodes, nesting, order
        and layout from its metadata when present, otherwise a flat
        skeleton from the markers (see portable.rebuild_nodes). Each
        function node's code goes through the normal Code -> Blocks matcher
        (unmatched lines stay as Raw Code, so nothing is lost). Returns the
        diagnostics list, or None if the text has no node markers."""
        if not portable.NODE_MARKER_RE.search(text):
            return None
        _n, meta, _d = portable.parse_portable(text)
        sidecar_meta, sidecar_notes = None, []
        if sidecar_text is not None:
            sidecar_meta, sidecar_notes = portable.parse_sidecar(sidecar_text)
        if meta is None:
            meta = sidecar_meta
        lang = language or (meta or {}).get("language")
        if not (isinstance(lang, str) and os.path.isdir(os.path.join(self.languages_path, lang))):
            lang = self.current_language

        self.sync_active_tab_state()
        placeholder = make_node("main", node_id="main", blocks=[])
        self.tabs.append(
            {
                "title": title,
                "language": lang,
                "nodes": [placeholder],
                "active_node_id": "main",
                "filepath": None,
                "dirty": False,
            }
        )
        self.switch_to_tab(len(self.tabs) - 1)  # loads the language + palette

        nodes, active, diagnostics = self.nodes_from_portable_text(text, lang, sidecar_meta, sidecar_notes)
        if not nodes:
            nodes = [make_node("main", node_id="main", blocks=[])]
            active = "main"
        tab = self.tabs[self.active_tab_index]
        tab["nodes"], tab["active_node_id"], tab["dirty"] = nodes, active, True
        self.project_blocks = self.get_active_node(tab)["blocks"]
        self.view_mode = "file"
        self.refresh_workspace()
        self.refresh_tab_bar()
        return diagnostics

    def get_clean_code(self):
        """Code-panel text with markers/metadata removed - what Run, the
        terminal and VS Code use, identical to the pre-marker output."""
        return portable.strip_portable(self.code_text.get(1.0, tk.END), self.get_comment_token(self.current_language)).strip()

    def update_generated_code(self):
        """Generate code from every node's blocks in the active tab,
        concatenated in node order (see all_tab_blocks_concatenated),
        and write it into the right-hand code panel. Delegates the
        actual generation to generate_code_for_tab() (Files-layer code
        view reuses that same logic for other tabs)."""
        self.__dict__["_eye_map"] = None  # the eyedropper's source map is of the code that was here before
        lang = self.lang_var.get()
        tab = self.tabs[self.active_tab_index] if getattr(self, "tabs", None) else None
        code = (
            self.generate_code_for_tab(tab, lang) if tab is not None else self.generate_code_for_tab({"language": lang, "nodes": []}, lang)
        )
        if tab is not None and code.strip() and self.show_markers_setting():
            code_shown = self.generate_portable_for_tab(tab, lang, embed_meta=self.embed_meta_setting())
        else:
            code_shown = code

        if getattr(self, "sync_banner", None) is not None:
            self.hide_sync_banner()  # the panel is being rewritten from blocks
        text = code_shown if code else "# No code generated yet\n# Add blocks from the palette!"
        if self.code_text.get("1.0", "end-1c") != text:  # the same text: leave the panel (and its colours) alone
            self._code_internal = True
            try:
                self.code_text.delete(1.0, tk.END)
                self.code_text.insert(tk.END, text)
            finally:
                self._code_internal = False

        if hasattr(self, "schedule_line_check"):
            self.schedule_line_check(50)
        line_count = len([l for l in code.split('\n') if l.strip()])
        self.line_count_label.config(text=f"{line_count} lines")

    def save_project(self):
        """Save (Ctrl+S): straight to the file this project already lives in; a project
        that has no file yet asks where (Save As)."""
        self.sync_active_tab_state()
        ws = self.workspaces[self.active_ws_index]
        if ws.get("filepath"):
            if self._write_project_file(ws["filepath"], quiet=True):
                self.show_change_bar(f"Saved to {ws['filepath']}", undo=False)
            return
        self.save_project_as()

    def save_project_as(self):
        """Save As (Ctrl+Shift+S) - shows a small dialog to name the file and
        choose where it goes: Blockliner's own saves folder, or any
        custom location via the normal file browser."""
        self.sync_active_tab_state()
        if all(self._file_is_blank(f) for f in self.tabs) and len(self.tabs) < 2:
            messagebox.showinfo("Nothing to Save", "Add some blocks first!")
            return
        ws = self.workspaces[self.active_ws_index]
        default_name = os.path.splitext(os.path.basename(ws["filepath"]))[0] if ws.get("filepath") else f"project_{self.current_language}"

        dialog = tk.Toplevel(self)
        dialog.title("Save Project")
        dialog.geometry("440x230")
        dialog.configure(bg=DARK_PANEL)
        dialog.transient(self)
        safe_grab_set(dialog)

        dialog.update_idletasks()
        x = (dialog.winfo_screenwidth() // 2) - (dialog.winfo_width() // 2)
        y = (dialog.winfo_screenheight() // 2) - (dialog.winfo_height() // 2)
        dialog.geometry(f"+{x}+{y}")

        tk.Label(dialog, text="\U0001f4be Save Project", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 12, "bold")).pack(pady=(15, 10))

        name_frame = tk.Frame(dialog, bg=DARK_PANEL)
        name_frame.pack(fill=tk.X, padx=20)
        tk.Label(name_frame, text="File name:", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        name_entry = tk.Entry(name_frame, bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, highlightthickness=1, highlightbackground=DARK_BORDER)
        name_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 0), ipady=4)
        name_entry.insert(0, default_name)
        name_entry.focus_set()
        name_entry.select_range(0, tk.END)

        tk.Label(dialog, text=f"App folder is: {BLOCKLINER_SAVES_PATH}", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8, "italic")).pack(
            pady=(12, 2)
        )

        def do_save_to_app_folder():
            name = name_entry.get().strip()
            if not name:
                messagebox.showwarning("Name Required", "Please enter a file name.")
                return
            if not name.lower().endswith(".json"):
                name += ".json"
            os.makedirs(BLOCKLINER_SAVES_PATH, exist_ok=True)
            filepath = os.path.join(BLOCKLINER_SAVES_PATH, name)
            if (
                os.path.exists(filepath)
                and os.path.abspath(filepath) != os.path.abspath(ws.get("filepath") or "")
                and not messagebox.askyesno(
                    "Replace file?",
                    f"'{name}' already exists in the app folder.\n\nReplace it? (the old version is kept next to it as a .bak file)",
                    parent=dialog,
                )
            ):
                return
            if self._write_project_file(filepath):
                dialog.destroy()

        def do_save_custom_location():
            name = name_entry.get().strip() or f"project_{self.current_language}"
            if not name.lower().endswith(".json"):
                name += ".json"
            filepath = filedialog.asksaveasfilename(
                initialfile=name,
                defaultextension=".json",
                filetypes=[("Blockliner Project", "*.json"), ("All Files", "*.*")],
                title="Save Blockliner Project",
            )
            if filepath and self._write_project_file(filepath):
                dialog.destroy()

        btn_frame = tk.Frame(dialog, bg=DARK_PANEL)
        btn_frame.pack(pady=12)
        tk.Button(
            btn_frame,
            text="\U0001f4c1 Save to App Folder",
            bg="#4ec9b0",
            fg="#000000",
            relief=tk.FLAT,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
            command=do_save_to_app_folder,
            padx=12,
            pady=7,
        ).pack(side=tk.LEFT, padx=5)
        tk.Button(
            btn_frame,
            text="\U0001f5c2 Choose Custom Location...",
            bg="#3a3a3a",
            fg=DARK_FG,
            relief=tk.FLAT,
            cursor="hand2",
            font=("Segoe UI", 9),
            command=do_save_custom_location,
            padx=12,
            pady=7,
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(dialog, text="Cancel", bg="#888888", fg="white", relief=tk.FLAT, cursor="hand2", command=dialog.destroy).pack(
            pady=(2, 10)
        )

        dialog.bind("<Escape>", lambda e: dialog.destroy())
        dialog.bind("<Return>", lambda e: do_save_to_app_folder())

    def _file_is_blank(self, tab):
        """No blocks anywhere and a single node: nothing worth saving."""
        return len(tab["nodes"]) < 2 and not any(n["blocks"] for n in self.all_function_nodes(tab))

    def _write_project_file(self, filepath, quiet=False):
        """Write the whole workspace (every file in this tab) as JSON, all at once (a crash
        mid-save leaves the old file whole; the previous version stays as '<name>.bak').
        Returns True on success."""
        try:
            self.sync_active_tab_state()
            ws = self.workspaces[self.active_ws_index]
            newer = project_file.file_newer_version(filepath)
            if (
                newer
                and ws.get("newer_ok") != (filepath, newer)
                and not messagebox.askyesno(
                    "Newer project file",
                    f"{os.path.basename(filepath)} was saved by a newer Blockliner (file format {newer}; this one writes "
                    f"{project_file.WORKSPACE_VERSION}).\n\nSaving over it drops whatever the newer version added. "
                    "(The old file stays beside it as a .bak.)\n\nSave over it anyway? Choose No, then use Save As to keep both.",
                )
            ):
                return False
            if newer:
                ws["newer_ok"] = (filepath, newer)  # asked once per file
            text = project_file.dumps_workspace(
                ws["files"], ws["active_index"], ws.get("groups"), ws.get("requirements"), ws.get("run_config"), ws.get("needs")
            )
            safe_write.write_text_atomic(filepath, text, keep_backup=True)

            ws["filepath"] = filepath
            ws["title"] = os.path.splitext(os.path.basename(filepath))[0]
            for f in ws["files"]:
                f["dirty"] = False
            self.refresh_tab_bar()
            if hasattr(self, "forget_recovery"):
                self.forget_recovery(ws)

            if not quiet:
                self.maybe_notify("Saved", f"Project saved to:\n{filepath}")
            return True
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save: {e}")
            return False

    def open_path(self, path):
        """Open a file or folder handed to Blockliner from outside ("Open with"). A project is loaded; a source file is
        linked, so what you change is written back to that file (it asks first); a folder is linked."""
        path = os.path.abspath(path)
        if os.path.isdir(path):
            return self.follow_folder(path)
        if not os.path.isfile(path):
            messagebox.showerror("Can't Open", f"There is no such file:\n{path}")
            return None
        if path.lower().endswith((".json", ".blockliner")) and self._looks_like_project(path):
            return self.load_project(path)
        if os.path.splitext(path)[1].lower() in FOLLOW_EXTENSIONS:
            return self.follow_file(path)
        messagebox.showinfo("Can't Open", f"Blockliner doesn't open this kind of file:\n{os.path.basename(path)}")
        return None

    @staticmethod
    def _looks_like_project(path):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return False
        return isinstance(data, dict) and any(key in data for key in ("files", "nodes", "blocks"))

    def load_project(self, path=None):
        """Load a project JSON. A blank, untouched tab is reused; any
        other tab is left alone and the project opens in a NEW tab.
        Either way it lands on the Files layer."""
        initial_dir = BLOCKLINER_SAVES_PATH if os.path.isdir(BLOCKLINER_SAVES_PATH) else "."
        filename = path or filedialog.askopenfilename(
            filetypes=[("Blockliner Project", "*.json"), ("All Files", "*.*")], title="Load Blockliner Project", initialdir=initial_dir
        )
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    project_data = json.load(f)
                problem = doc_types.unsupported_message(project_data)
                if problem:
                    messagebox.showerror("Load Error", problem)
                    return
                files, active_index, notes = project_file.parse_workspace_data(
                    project_data, self.get_available_languages(), self.current_language
                )
                stem = os.path.splitext(os.path.basename(filename))[0]
                for i, fl in enumerate(files):
                    fl["filepath"] = None
                    fl["dirty"] = False
                    if not fl.get("title"):
                        fl["title"] = stem if len(files) == 1 else f"File {i + 1}"

                self.sync_active_tab_state()
                ws = self.workspaces[self.active_ws_index]
                blank = len(ws["files"]) == 1 and not self.workspace_dirty(ws) and self._file_is_blank(ws["files"][0])
                if blank:
                    ws.update(
                        {
                            "files": files,
                            "active_index": active_index,
                            "title": stem,
                            "filepath": filename,
                            "groups": project_file.parse_workspace_groups(project_data),
                            "requirements": project_file.parse_workspace_requirements(project_data),
                            "run_config": project_file.parse_workspace_run_config(project_data),
                            "needs": project_file.parse_workspace_needs(project_data),
                        }
                    )
                    self._show_active_file("files")
                else:
                    self.new_workspace(
                        files=files,
                        title=stem,
                        filepath=filename,
                        active_index=active_index,
                        groups=project_file.parse_workspace_groups(project_data),
                        requirements=project_file.parse_workspace_requirements(project_data),
                        run_config=project_file.parse_workspace_run_config(project_data),
                        needs=project_file.parse_workspace_needs(project_data),
                    )
                msg = f"Project loaded from:\n{filename}"
                if notes:
                    msg += "\n\n" + "\n".join(sorted(set(notes)))
                self.maybe_notify("Loaded", msg)
                self.check_project_needs()
            except Exception as e:
                messagebox.showerror("Load Error", f"Failed to load: {e}")

    EXPORT_FORMS = ("plain", "markers", "full")

    def export_text_for(self, form):
        """The text to export: "plain" (no Blockliner data), "markers" (node marker lines, no layout) or "full"
        (markers plus the layout/metadata block, so it reopens as the same nodes)."""
        self.sync_active_tab_state()
        tab = self.tabs[self.active_tab_index]
        lang = tab["language"]
        with self._language_scope(lang):
            if form == "plain":
                return portable.strip_portable(self.generate_code_for_tab(tab, lang), self.get_comment_token(lang)).strip()
            return self.generate_portable_for_tab(tab, lang, embed_meta=(form == "full")).strip()

    def export_code(self, form=None):
        """Export generated code to file. `form` = "plain" / "markers" / "full" picks the shape;
        None follows the Settings (show markers, save format)."""
        code = self.export_text_for(form) if form in self.EXPORT_FORMS else self.code_text.get(1.0, tk.END).strip()
        if not code or code.startswith("# No code"):
            messagebox.showinfo("Nothing to Export", "Generate some code first!")
            return

        lang = self.lang_var.get()
        ext = export_helpers.file_ending(lang, LANGUAGE_EXTENSIONS)

        filename = filedialog.asksaveasfilename(
            defaultextension=ext, filetypes=[("Source Code", f"*{ext}"), ("All Files", "*.*")], title=f"Export {lang.title()} Code"
        )
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(code)
                note = ""
                if form in self.EXPORT_FORMS:
                    note = {
                        "plain": "\n(plain code, no node data)",
                        "markers": "\n(node markers only, no layout data)",
                        "full": "\n(with node markers and layout data)",
                    }[form]
                elif not self.show_markers_setting():
                    note = "\n(markers hidden - exported plain code, no node data)"
                elif not self.embed_meta_setting():
                    note = self.write_sidecar_for_active_tab(filename, lang)
                self.maybe_notify("Exported", f"Code exported to:\n{filename}{note}")
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export: {e}")

    def write_sidecar_for_active_tab(self, code_path, lang):
        """Write <code_path>.blockliner.json for the active tab's nodes (or
        remove a stale one when there are no nodes). Returns a note for the
        export popup."""
        tab = self.tabs[self.active_tab_index] if getattr(self, "tabs", None) else None
        side = portable.sidecar_path(code_path)
        if tab is None or not tab.get("nodes"):
            return ""
        with self._language_scope(lang):
            hashes = self.node_hashes_for_tab(tab, lang)
        meta = portable.build_metadata(tab["nodes"], lang, tab.get("active_node_id"), hashes)
        with open(side, "w", encoding="utf-8") as f:
            f.write(portable.render_sidecar(meta))
        return f"\n{side}"

    def run_folder(self):
        """A private temp folder for scripts we hand to a terminal (made once per
        session; never the current folder, which a packaged app may not own)."""
        folder = self.__dict__.get("_run_folder")
        if folder is None or not os.path.isdir(folder):
            folder = self.__dict__["_run_folder"] = export_helpers.private_folder()
        return folder

    def run_recipe_for(self, lang):
        """The language pack's validated "run" recipe (see run_recipe.py), or None."""
        import run_recipe
        from engine.loader import load_language_pack

        try:
            manifest, _ = load_language_pack(os.path.join(self.languages_path, lang), verbose=False)
        except Exception:
            manifest = None
        return run_recipe.clean((manifest or {}).get("run"))

    def run_in_terminal(self):
        """Run code in an external terminal, following the language pack's run recipe."""
        import run_recipe

        code = self.get_clean_code()
        if not code or code.startswith("# No code"):
            messagebox.showwarning("No Code", "Generate some code first!")
            return
        lang = self.lang_var.get()
        recipe = self.run_recipe_for(lang)
        if recipe is None:
            messagebox.showinfo("Not Supported", f"Terminal execution for {lang} is not yet supported.")
            return
        try:
            ext = export_helpers.file_ending(lang, LANGUAGE_EXTENSIONS)
            folder = self.run_folder()
            preferred = self.settings.get(recipe["setting"]) if recipe.get("setting") else None
            plan = run_recipe.plan(recipe, code, folder, ext, preferred)
            if plan.missing:
                messagebox.showerror("Tool Not Found", plan.missing)
                return
            export_helpers.write_text(os.path.join(folder, plan.filename), code)
            for argv, label, start in plan.steps:
                if not start:
                    done = subprocess.run(argv, capture_output=True, text=True, cwd=folder)
                    if done.returncode != 0:
                        messagebox.showerror(label or "Build Error", f"{label or 'Step'} failed:\n\n{done.stderr or done.stdout}")
                        return
                elif os.name == "nt":
                    subprocess.Popen(["cmd", "/K"] + argv, cwd=folder)
                else:
                    term = self.settings.get("terminal_command", "gnome-terminal --").split()
                    subprocess.Popen(term + argv, cwd=folder)
            messagebox.showinfo("Running", f"{lang.title()} program is running in terminal!")
        except FileNotFoundError as e:
            messagebox.showerror("Error", f"Could not open terminal:\n{e}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not run code:\n{e}")

    def open_in_vscode(self):
        """Open generated code in VS Code"""
        code = self.get_clean_code()
        if not code or code.startswith("# No code"):
            messagebox.showwarning("No Code", "Generate some code first!")
            return

        try:
            lang = self.lang_var.get()
            ext = export_helpers.file_ending(lang, LANGUAGE_EXTENSIONS)

            # Create a temp file
            temp_file = os.path.join(export_helpers.private_folder(), f"blockliner_script{ext}")
            token = self.get_comment_token(lang)
            export_helpers.write_text(temp_file, export_helpers.header(token, lang, [f"Project blocks: {len(self.project_blocks)}"]) + code)

            # Try to open in VS Code
            try:
                subprocess.Popen(['code', temp_file])
                messagebox.showinfo("VS Code", f"Opening in VS Code!\n\nFile: {temp_file}")
            except FileNotFoundError:
                # VS Code not in PATH, try full path
                if os.name == 'nt':  # Windows
                    vscode_path = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe")
                    if os.path.exists(vscode_path):
                        subprocess.Popen([vscode_path, temp_file])
                        messagebox.showinfo("VS Code", f"Opening in VS Code!\n\nFile: {temp_file}")
                    else:
                        raise FileNotFoundError("VS Code not found")
                else:
                    raise FileNotFoundError("VS Code not found")
        except FileNotFoundError:
            messagebox.showerror(
                "VS Code Not Found",
                "Could not find VS Code.\n\nPlease install VS Code or add it to your PATH.\n\nAlternatively, use 'Export Code' to save the file manually.",
            )
        except Exception as e:
            messagebox.showerror("Error", f"Could not open VS Code:\n{e}")

    def export_and_run(self):
        """Export code and provide run instructions"""
        code = self.get_clean_code()
        if not code or code.startswith("# No code"):
            messagebox.showwarning("No Code", "Generate some code first!")
            return

        lang = self.lang_var.get()
        ext = export_helpers.file_ending(lang, LANGUAGE_EXTENSIONS)

        filename = filedialog.asksaveasfilename(
            defaultextension=ext, filetypes=[("Source Code", f"*{ext}"), ("All Files", "*.*")], title=f"Export {lang.title()} Code"
        )

        if filename:
            try:
                export_helpers.write_text(filename, export_helpers.header(self.get_comment_token(lang), lang) + code)

                import run_recipe

                recipe = self.run_recipe_for(lang)
                instruction = (
                    run_recipe.describe(recipe, os.path.basename(filename)) if recipe else "Run with appropriate compiler/interpreter"
                )

                messagebox.showinfo("Exported!", f"Code exported to:\n{filename}\n\nTo run:\n{instruction}")
            except Exception as e:
                messagebox.showerror("Export Error", f"Failed to export: {e}")
