# Blockliner: ui_importfiles.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Import files: pick several files (or a folder), look at the nodes each would become, change that, then create them.

Nothing is made until Create. The window lists every file with its nodes (a Python class shows its methods under it);
a node can be left out, renamed or merged with the next one, the way the code is cut can be changed for all files, and
the nodes go either into one new tab per file or into the file that is open. The plans (import_plan.py) hold the
choices; creating them goes through the same marker text the app already opens, so what is shown is what is made."""

import os
import tkinter as tk
from tkinter import messagebox, ttk

import import_plan
import project_scan
import ui_filepicker as filedialog
from ui_common import BLOCK_BG, DARK_ACCENT, DARK_BG, DARK_BORDER, DARK_FG, DARK_PANEL, LANGUAGE_EXTENSIONS

PREVIEW_CHARS = 30000
GREY = "#777777"


def _box_image(master, state):
    """A 14 px tick box drawn pixel by pixel: "on", "off", "dim" (cannot be ticked now) or "none" (no box)."""
    img = tk.PhotoImage(master=master, width=14, height=14)
    if state == "none":
        return img
    edge = {"on": "#c8c8c8", "off": "#8a8a8a", "dim": "#4a4a4a"}[state]
    img.put(edge, to=(1, 1, 13, 13))
    img.put(DARK_ACCENT if state == "on" else "#1e1e1e", to=(2, 2, 12, 12))
    if state == "on":
        for x, y in ((3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6), (9, 5), (10, 4)):
            img.put("#ffffff", to=(x, y, x + 2, y + 2))
    return img


def _rel_names(paths):
    """Short names for picked files: the file name, with its folder in front when two share one."""
    names = [os.path.basename(p) for p in paths]
    return [n if names.count(n) == 1 else f"{os.path.basename(os.path.dirname(p))}/{n}" for p, n in zip(paths, names)]


class ImportFilesDialog:
    def __init__(self, app, entries=(), title="Import files", note=""):
        self.app, self.plans, self.skipped, self.rows = app, [], [], {}
        self.strategy = import_plan.DEFAULT_STRATEGY
        win = self.win = tk.Toplevel(app)
        win.title(title)
        win.geometry("1040x660")
        win.minsize(780, 480)
        win.configure(bg=DARK_BG)
        win.transient(app)
        self.images = {s: _box_image(win, s) for s in ("on", "off", "dim", "none")}
        self.mode = tk.StringVar(master=win, value="tabs")
        self.strategy_var = tk.StringVar(master=win, value=dict(import_plan.STRATEGIES)[self.strategy])
        self.name_var = tk.StringVar(master=win)
        self.include_var = tk.BooleanVar(master=win, value=True)
        self._build(note)
        self.add_entries(entries)
        win.bind("<Escape>", lambda _e: win.destroy())

    # ---- the window ---------------------------------------------------------------------------------------------
    def _button(self, parent, text, command, primary=False, **kw):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=DARK_ACCENT if primary else "#3a3a3a",
            fg="#ffffff" if primary else DARK_FG,
            relief=tk.FLAT,
            cursor="hand2",
            padx=10,
            font=("Segoe UI", 9, "bold" if primary else "normal"),
            **kw,
        )

    def _check(self, parent, text, **kw):
        return tk.Checkbutton(
            parent,
            text=text,
            bg=DARK_BG,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_BG,
            activeforeground=DARK_FG,
            font=("Segoe UI", 9),
            **kw,
        )

    def _build(self, note):
        win = self.win
        bottom = tk.Frame(win, bg=DARK_BG)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(4, 10))  # packed first: never clipped
        self.summary = tk.Label(bottom, text="", bg=DARK_BG, fg="#aaaaaa", font=("Segoe UI", 9), anchor="w")
        self.summary.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._button(bottom, "Cancel", win.destroy).pack(side=tk.RIGHT)
        self.create_btn = self._button(bottom, "Create", self.create, primary=True)
        self.create_btn.pack(side=tk.RIGHT, padx=(0, 8))

        top = tk.Frame(win, bg=DARK_BG)
        top.pack(fill=tk.X, padx=10, pady=(10, 4))
        self._button(top, "Add files...", self.add_files).pack(side=tk.LEFT)
        self._button(top, "Add folder...", self.add_folder).pack(side=tk.LEFT, padx=(6, 0))
        self.remove_btn = self._button(top, "Remove file", self.remove_file)
        self.remove_btn.pack(side=tk.LEFT, padx=(6, 0))
        self.note = tk.Label(top, text=note, bg=DARK_BG, fg="#888888", font=("Segoe UI", 9), anchor="e")
        self.note.pack(side=tk.RIGHT, fill=tk.X, expand=True)

        opts = tk.Frame(win, bg=DARK_BG)
        opts.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(opts, text="Split code into nodes:", bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        box = ttk.Combobox(opts, textvariable=self.strategy_var, values=[v for _k, v in import_plan.STRATEGIES], state="readonly", width=62)
        box.pack(side=tk.LEFT, padx=(6, 0))
        box.bind("<<ComboboxSelected>>", lambda _e: self.change_strategy())
        self.strategy_box = box
        where = tk.Frame(win, bg=DARK_BG)
        where.pack(fill=tk.X, padx=10, pady=(0, 4))
        tk.Label(where, text="Put them:", bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        for value, text in (("tabs", "in a new tab for each file"), ("file", "in the open file")):
            tk.Radiobutton(
                where,
                text=text,
                value=value,
                variable=self.mode,
                command=self.update_state,
                bg=DARK_BG,
                fg=DARK_FG,
                selectcolor=DARK_BG,
                activebackground=DARK_BG,
                activeforeground=DARK_FG,
                font=("Segoe UI", 9),
            ).pack(side=tk.LEFT, padx=(8, 0))
        self.open_label = tk.Label(where, text="", bg=DARK_BG, fg="#888888", font=("Segoe UI", 9))
        self.open_label.pack(side=tk.LEFT, padx=(8, 0))

        panes = tk.PanedWindow(win, orient=tk.HORIZONTAL, sashwidth=6, bg=DARK_BG, bd=0)
        panes.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)
        left = tk.Frame(panes, bg=DARK_BG)
        right = tk.Frame(panes, bg=DARK_BG)
        panes.add(left, minsize=300, width=430)
        panes.add(right, minsize=300)

        style = ttk.Style(win)
        style.configure("ImportPlan.Treeview", background=DARK_BG, fieldbackground=DARK_BG, foreground=DARK_FG, borderwidth=0, rowheight=24)
        style.map("ImportPlan.Treeview", background=[("selected", DARK_ACCENT)], foreground=[("selected", "white")])
        style.configure("ImportPlan.Treeview.Heading", background=DARK_PANEL, foreground="#aaaaaa", relief="flat")
        bar = ttk.Scrollbar(left, orient=tk.VERTICAL)
        bar.pack(side=tk.RIGHT, fill=tk.Y)
        tree = self.tree = ttk.Treeview(
            left, columns=("lines",), show=("tree", "headings"), style="ImportPlan.Treeview", selectmode="browse", yscrollcommand=bar.set
        )
        tree.heading("#0", text="Files and the nodes they become", anchor="w")
        tree.heading("lines", text="Lines", anchor="e")
        tree.column("#0", width=330, minwidth=180, stretch=True)
        tree.column("lines", width=60, minwidth=40, anchor="e", stretch=False)
        tree.tag_configure("dim", foreground=GREY)
        tree.tag_configure("child", foreground="#999999")
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bar.config(command=tree.yview)
        tree.bind("<Button-1>", self.on_click)
        tree.bind("<space>", lambda _e: self.toggle_selected())
        tree.bind("<<TreeviewSelect>>", lambda _e: self.show_selection())

        self.title_label = tk.Label(right, text="", bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 10, "bold"), anchor="w")
        self.title_label.pack(fill=tk.X)
        row = tk.Frame(right, bg=DARK_BG)
        row.pack(fill=tk.X, pady=4)
        tk.Label(row, text="Name:", bg=DARK_BG, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.name_entry = tk.Entry(
            row,
            textvariable=self.name_var,
            bg=BLOCK_BG,
            fg=DARK_FG,
            insertbackground=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
            highlightcolor=DARK_ACCENT,
            font=("Segoe UI", 10),
        )
        self.name_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6, ipady=2)
        self.name_entry.bind("<Return>", lambda _e: self.apply_name())
        self.name_entry.bind("<FocusOut>", lambda _e: self.apply_name())
        row2 = tk.Frame(right, bg=DARK_BG)
        row2.pack(fill=tk.X)
        self.include_check = self._check(row2, "Include", variable=self.include_var, command=self.on_include)
        self.include_check.pack(side=tk.LEFT)
        self.merge_btn = self._button(row2, "Merge with the next node", self.merge)
        self.merge_btn.pack(side=tk.RIGHT)
        self.hint = tk.Label(right, text="", bg=DARK_BG, fg="#888888", font=("Segoe UI", 8), anchor="w", justify="left", wraplength=480)
        self.hint.pack(fill=tk.X, pady=(2, 0))
        frame = tk.Frame(right, bg=DARK_BG)
        frame.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
        ybar = ttk.Scrollbar(frame, orient=tk.VERTICAL)
        ybar.pack(side=tk.RIGHT, fill=tk.Y)
        self.preview = tk.Text(
            frame,
            bg=BLOCK_BG,
            fg="#d0d0d0",
            relief=tk.FLAT,
            wrap=tk.NONE,
            font=("Consolas", 10),
            state=tk.DISABLED,
            yscrollcommand=ybar.set,
        )
        self.preview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ybar.config(command=self.preview.yview)

    # ---- the files --------------------------------------------------------------------------------------------
    def active_tab(self):
        return self.app.tabs[self.app.active_tab_index]

    def add_entries(self, entries):
        """project_scan rows; files that cannot be imported are listed under "Skipped" with the reason."""
        known = {os.path.realpath(p.path) for p in self.plans} | {os.path.realpath(e["path"]) for e in self.skipped}
        for entry in entries:
            real = os.path.realpath(entry["path"])
            if real in known:
                continue
            known.add(real)
            lang = entry.get("language")
            if entry["ok"] and not os.path.isdir(os.path.join(self.app.languages_path, lang)):
                entry = dict(entry, ok=False, reason=f"the {lang} language is not set up in Blockliner")
            try:
                text = project_scan.read_text(entry["path"]) if entry["ok"] else None
            except OSError as exc:
                entry, text = dict(entry, ok=False, reason=exc.strerror or "cannot be read"), None
            if text is not None and not text.strip():
                entry, text = dict(entry, ok=False, reason="the file is empty"), None
            if text is None:
                self.skipped.append(entry)
            else:
                self.plans.append(import_plan.FilePlan(entry, text, self.strategy))
        self.refill()

    def add_files(self):
        paths = filedialog.askopenfilenames(parent=self.win, title="Choose files to import", filetypes=_file_types())
        if paths:
            names = _rel_names(paths)
            self.add_entries([project_scan.file_entry(p, n, LANGUAGE_EXTENSIONS) for p, n in zip(paths, names)])

    def add_folder(self):
        folder = filedialog.askdirectory(parent=self.win, title="Import folder - pick the project's root folder")
        if folder:
            entries, truncated = project_scan.scan_folder(folder, LANGUAGE_EXTENSIONS)
            entries = [e for e in entries if e["ok"] or e["language"]]  # files of no known type are not worth a row
            self.add_entries(entries)
            if truncated:
                self.note.configure(text=f"Only the first {project_scan.MAX_FILES} files of the folder were looked at.")

    def remove_file(self):
        picked = self.selected_row()
        if picked is None:
            return
        fp = picked[1]
        if fp in self.plans:
            self.plans.remove(fp)
        elif fp in self.skipped:
            self.skipped.remove(fp)
        self.refill()

    def change_strategy(self):
        key = next((k for k, v in import_plan.STRATEGIES if v == self.strategy_var.get()), self.strategy)
        if key == self.strategy:
            return
        if any(p.edited for p in self.plans) and not messagebox.askyesno(
            "Split again?",
            "Cutting the code another way starts the node lists over: the names, merges and ticks you changed are lost.\n\nContinue?",
            parent=self.win,
        ):
            self.strategy_var.set(dict(import_plan.STRATEGIES)[self.strategy])
            return
        self.strategy = key
        keep = {p.path: p.include for p in self.plans}
        for plan in self.plans:
            plan.split(key)
            plan.include = keep[plan.path]
        self.refill()

    # ---- the list ---------------------------------------------------------------------------------------------
    def usable(self, plan):
        """Does Create use this file? (in the open file, only files of that file's language)"""
        return self.mode.get() == "tabs" or plan.language == self.active_tab()["language"]

    def _image(self, ticked, available):
        return self.images["dim" if not available else ("on" if ticked else "off")]

    def refill(self, select=None):
        tree = self.tree
        opened = {iid for iid in self.rows if tree.exists(iid) and tree.item(iid, "open")}
        chosen = select or (tree.selection()[0] if tree.selection() else None)
        first = not self.rows
        tree.delete(*tree.get_children())
        self.rows = {}
        roomy = len(self.plans) <= 12
        for i, plan in enumerate(self.plans):
            fid = f"f{i}"
            self.rows[fid] = ("file", plan, None)
            tree.insert(
                "",
                "end",
                iid=fid,
                text=f" {plan.title}   ({plan.language})",
                values=(sum(n.lines for n in plan.nodes),),
                open=fid in opened or (first and roomy),
            )
            for j, node in enumerate(plan.nodes):
                nid = f"f{i}n{j}"
                self.rows[nid] = ("node", plan, node)
                tree.insert(fid, "end", iid=nid, text=f" {node.name}", values=(node.lines,), open=nid in opened)
                for k, (cname, ccode) in enumerate(node.children):
                    cid = f"{nid}c{k}"
                    self.rows[cid] = ("child", plan, (cname, ccode))
                    tree.insert(
                        nid,
                        "end",
                        iid=cid,
                        text=f" {cname}",
                        values=(import_plan.count_lines(ccode),),
                        image=self.images["none"],
                        tags=("child",),
                    )
        if self.skipped:
            tree.insert(
                "", "end", iid="skipped", text=f" Skipped ({len(self.skipped)})", open=False, image=self.images["none"], tags=("dim",)
            )
            for n, entry in enumerate(self.skipped):
                sid = f"s{n}"
                self.rows[sid] = ("skip", entry, None)
                tree.insert(
                    "skipped", "end", iid=sid, text=f" {entry['rel']}   - {entry['reason']}", image=self.images["none"], tags=("dim",)
                )
        self.restyle()
        if chosen and tree.exists(chosen):
            tree.selection_set(chosen)
            tree.see(chosen)
        elif self.plans:
            tree.selection_set("f0")
        self.show_selection()
        self.update_state()

    def restyle(self, only=None):
        """Tick boxes and greying for every row (or the rows of one plan), from the plans' choices."""
        tree = self.tree
        for iid, (kind, plan, node) in self.rows.items():
            if only is not None and plan is not only:
                continue
            if kind == "file":
                ok = self.usable(plan)
                tree.item(iid, image=self._image(plan.include, ok), tags=() if ok else ("dim",))
            elif kind == "node":
                ok = self.usable(plan) and plan.include
                tree.item(iid, image=self._image(node.include, ok), tags=() if ok else ("dim",))

    def selected_row(self):
        picked = self.tree.selection()
        return self.rows.get(picked[0]) if picked else None

    def selected_node_index(self):
        row = self.selected_row()
        if row is None or row[0] != "node":
            return None
        return row[1].nodes.index(row[2])

    def toggle(self, iid):
        kind, plan, node = self.rows.get(iid, (None, None, None))
        if kind == "file":
            plan.include = not plan.include
        elif kind == "node":
            node.include = not node.include
            plan.edited = True
        else:
            return
        self.restyle(only=plan)
        self.show_selection()
        self.update_state(restyle=False)

    def toggle_selected(self):
        picked = self.tree.selection()
        if picked:
            self.toggle(picked[0])
        return "break"

    def on_click(self, event):
        iid = self.tree.identify_row(event.y)
        if iid and self.tree.identify_element(event.x, event.y).endswith("image"):
            self.toggle(iid)
            return "break"
        return None

    # ---- the right side ---------------------------------------------------------------------------------------
    def show_selection(self):
        row = self.selected_row()
        editable = row is not None and row[0] in ("file", "node")
        self.name_entry.configure(state=tk.NORMAL if editable else tk.DISABLED)
        self.include_check.configure(state=tk.NORMAL if editable else tk.DISABLED)
        self.merge_btn.configure(state=tk.DISABLED)
        self.remove_btn.configure(state=tk.NORMAL if row is not None and row[0] in ("file", "skip") else tk.DISABLED)
        self.hint.configure(text="")
        if row is None:
            self.title_label.configure(text="Add files or a folder to see the nodes they would become.")
            self._show_text("")
            self.name_var.set("")
            return
        kind, plan, node = row
        if kind == "file":
            self.title_label.configure(text=f"{plan.rel}   ({plan.language}, {import_plan.count_lines(plan.text)} lines)")
            self.name_var.set(plan.title)
            self.include_var.set(plan.include)
            self.hint.configure(text="The name is the tab the file's nodes go into.")
            self._show_text(plan.text)
        elif kind == "node":
            self.title_label.configure(text=f"{plan.title} > {node.name}   ({node.lines} lines)")
            self.name_var.set(node.name)
            self.include_var.set(node.include)
            index = plan.nodes.index(node)
            can = plan.can_merge(index)
            self.merge_btn.configure(state=tk.NORMAL if can else tk.DISABLED)
            if not can and index < len(plan.nodes) - 1:
                self.hint.configure(text="A class split into methods can't be merged. Choose \"a class stays one node\" above to merge it.")
            self._show_text(node.code)
        elif kind == "child":
            self.title_label.configure(text=f"{plan.title} > {node[0]}   (made from the class above)")
            self.name_var.set(node[0])
            self._show_text(node[1])
        else:
            self.title_label.configure(text=f"{plan['rel']}   (skipped)")
            self.name_var.set("")
            self.hint.configure(text=plan["reason"])
            self._show_text("")

    def _show_text(self, text):
        self.preview.configure(state=tk.NORMAL)
        self.preview.delete("1.0", tk.END)
        self.preview.insert("1.0", text if len(text) <= PREVIEW_CHARS else text[:PREVIEW_CHARS] + "\n... (the rest is not shown here)")
        self.preview.configure(state=tk.DISABLED)

    def on_include(self):
        picked = self.tree.selection()
        row = self.selected_row()
        if row and row[0] == "file":
            row[1].include = bool(self.include_var.get())
        elif row and row[0] == "node":
            row[2].include = bool(self.include_var.get())
            row[1].edited = True
        else:
            return
        self.restyle()
        self.update_state()
        if picked:
            self.tree.selection_set(picked)

    def apply_name(self):
        row = self.selected_row()
        name = self.name_var.get().strip()
        if not row or not name:
            return
        iid = self.tree.selection()[0]
        if row[0] == "file" and name != row[1].title:
            row[1].title = name
            self.tree.item(iid, text=f" {name}   ({row[1].language})")
        elif row[0] == "node" and row[1].rename(row[1].nodes.index(row[2]), name):
            self.tree.item(iid, text=f" {row[2].name}")
            self.title_label.configure(text=f"{row[1].title} > {row[2].name}   ({row[2].lines} lines)")

    def merge(self):
        index = self.selected_node_index()
        row = self.selected_row()
        if index is None or not row[1].merge_with_next(index):
            return
        iid = f"f{self.plans.index(row[1])}n{index}"
        self.refill(select=iid)

    # ---- the summary and Create ---------------------------------------------------------------------------------
    def update_state(self, restyle=True):
        tab = self.active_tab()
        self.open_label.configure(text=f"({tab['title']}, {tab['language']})")
        if restyle:
            self.restyle()
        files, nodes, lines = import_plan.tally(self.plans, self.usable)
        left_out = [p for p in self.plans if p.include and not self.usable(p)]
        text = f"{files} file(s), {nodes} node(s), {lines} lines will be made."
        if left_out:
            text += f"  {len(left_out)} file(s) are in another language than the open file and are left out."
        self.summary.configure(text=text)
        self.create_btn.configure(
            text=f"Create {nodes} node(s)" if nodes else "Create",
            state=tk.NORMAL if nodes else tk.DISABLED,
            bg=DARK_ACCENT if nodes else "#2a2a2a",
        )

    def create(self):
        todo = [p for p in self.plans if self.usable(p)]
        many = sum(1 for p in todo if p.chosen())
        if many > 100 and not messagebox.askyesno(
            "Import many files",
            f"This makes {many} files and can take a minute or more, because every node's code is turned into blocks.\n\nContinue?",
            parent=self.win,
        ):
            return 0, 0
        self.create_btn.configure(state=tk.DISABLED)

        def progress(done, total):
            self.summary.configure(text=f"Making file {done} of {total}...")
            self.win.update_idletasks()

        files, nodes = self.app.create_from_import_plans(todo, self.mode.get(), progress)
        if files:
            self.win.destroy()
        else:
            self.app.bell()
            self.update_state()
        return files, nodes


def _file_types():
    pattern = " ".join(f"*{ext}" for ext in LANGUAGE_EXTENSIONS)
    return [("Code files", pattern), ("All files", "*.*")]


class ImportFilesMixin:
    def open_import_files_dialog(self, entries=(), title="Import files", note=""):
        """The Import files window for project_scan rows (may be empty: add files from inside)."""
        self.import_files_dialog = ImportFilesDialog(self, entries, title, note)
        return self.import_files_dialog

    def import_files_choose(self):
        """File > Import Files...: pick several files, then the preview."""
        paths = filedialog.askopenfilenames(title="Choose files to import", filetypes=_file_types())
        if not paths:
            return None
        entries = [project_scan.file_entry(p, n, LANGUAGE_EXTENSIONS) for p, n in zip(paths, _rel_names(paths))]
        return self.open_import_files_dialog(entries)

    def create_from_import_plans(self, plans, mode="tabs", progress=None):
        """Make the nodes the plans describe: mode "tabs" = a new tab per file, "file" = into the open file (only files in
        its language). One Undo step. `progress(done, total)` is called before each file. Returns (files made, nodes made)."""
        todo = [p for p in plans if p.chosen() and os.path.isdir(os.path.join(self.languages_path, p.language))]
        if mode == "file":
            todo = [p for p in todo if p.language == self.tabs[self.active_tab_index]["language"]]
        if not todo:
            return 0, 0
        self.record_project_undo("Import files")
        files = nodes = 0
        for done, plan in enumerate(todo, start=1):
            if progress is not None:
                progress(done, len(todo))
            marked = plan.marked_text(self.get_comment_token(plan.language) or "#")
            if mode == "file":
                made = self.add_text_as_nodes(None, marked=marked, quiet=True)
            else:
                made = self.load_portable_text(marked, title=plan.title, language=plan.language) is not None
            if made:
                files += 1
                nodes += len(plan.chosen())
        if files:
            if mode == "tabs" and files > 1:
                self.goto_layer("files")  # several new tabs: show them all
            self.show_change_bar(f"Imported {nodes} node(s) from {files} file(s)")
        else:
            self.drop_project_undo()
        return files, nodes
