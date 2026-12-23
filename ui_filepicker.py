# Blockliner: ui_filepicker.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blockliner's own open / save / choose-folder window, in the app's colours and with search.

The functions have the names and arguments of tkinter.filedialog, so callers only import this instead. The system's
own window is used where it is good already (Windows, macOS) or when Settings > Files asks for it."""

import os
import sys
import time
import tkinter as tk
from tkinter import filedialog as system_dialogs
from tkinter import messagebox, ttk

import file_browser as F
import file_preview
from ui_common import BLOCKLINER_SAVES_PATH, DARK_ACCENT, DARK_BG, DARK_BORDER, DARK_FG, DARK_PANEL, safe_grab_set

CHOICES = (("auto", "Automatic (Blockliner's on Linux)"), ("blockliner", "Blockliner's, with search"), ("system", "The system's"))
# set from the settings at start and on Save; None means "themed on Linux only"
use_system = None
_last_folder = ""


def configure(choice):
    """Apply the "file_windows" setting."""
    global use_system
    use_system = {"blockliner": False, "system": True}.get(choice)


def themed():
    return not (use_system if use_system is not None else not sys.platform.startswith("linux"))


def askopenfilename(**options):
    return _run("open", options) if themed() else system_dialogs.askopenfilename(**options)


def askopenfilenames(**options):
    """Several files at once: a tuple of paths (empty when cancelled)."""
    return _run("open_many", options) if themed() else tuple(system_dialogs.askopenfilenames(**options))


def asksaveasfilename(**options):
    return _run("save", options) if themed() else system_dialogs.asksaveasfilename(**options)


def askdirectory(**options):
    return _run("folder", options) if themed() else system_dialogs.askdirectory(**options)


def _run(mode, options):
    """Show the picker and wait for it; returns the chosen path or ""."""
    parent = options.get("parent") or tk._default_root
    before = parent.grab_current()
    picker = FilePicker(parent, mode, **options)
    safe_grab_set(picker.win)
    parent.wait_window(picker.win)
    if before is not None and before.winfo_exists():
        safe_grab_set(before)  # the dialog that opened us gets its input back
    return picker.result


def _places(start):
    home = os.path.expanduser("~")
    places = [("Home", home)]
    places += [(n, os.path.join(home, n)) for n in ("Desktop", "Documents", "Downloads")]
    places += [("Blockliner saves", BLOCKLINER_SAVES_PATH), ("Where you started", start), ("Computer", os.path.abspath(os.sep))]
    return [(n, p) for n, p in places if os.path.isdir(p)]


class FilePicker:
    def __init__(self, parent, mode, title="", filetypes=(), initialdir=None, initialfile="", defaultextension="", **_):
        self.mode, self.result, self.extension = mode, (() if mode == "open_many" else ""), defaultextension
        self.types = [(label, F.patterns_of(spec)) for label, spec in filetypes] or [("All files", [])]
        start = initialdir if initialdir and os.path.isdir(initialdir) else _last_folder
        self.folder = os.path.abspath(start if start and os.path.isdir(start) else os.path.expanduser("~"))
        self.rows, self.job, self.found = {}, None, None
        title = title or {"open": "Open", "open_many": "Open files", "save": "Save", "folder": "Choose a folder"}[mode]

        win = self.win = tk.Toplevel(parent)
        win.title(title)
        win.configure(bg=DARK_PANEL)
        win.geometry("860x560")
        win.minsize(620, 420)
        win.transient(parent.winfo_toplevel())
        entry_style = dict(
            bg=DARK_BG,
            fg=DARK_FG,
            insertbackground=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
            highlightcolor=DARK_ACCENT,
            font=("Segoe UI", 10),
        )
        flat = dict(bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=12, pady=3, font=("Segoe UI", 9))
        style = ttk.Style(win)
        style.configure("Picker.Treeview", background=DARK_BG, fieldbackground=DARK_BG, foreground=DARK_FG, borderwidth=0, rowheight=26)
        style.map("Picker.Treeview", background=[("selected", DARK_ACCENT)], foreground=[("selected", "white")])
        style.configure("Picker.Treeview.Heading", background=DARK_PANEL, foreground="#aaaaaa", relief="flat")

        top = tk.Frame(win, bg=DARK_PANEL)
        top.pack(fill=tk.X, padx=10, pady=(10, 4))
        tk.Button(top, text="↑ Up", command=self.up, **flat).pack(side=tk.LEFT)
        self.path_var = tk.StringVar(master=win)
        path_entry = tk.Entry(top, textvariable=self.path_var, **entry_style)
        path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8, ipady=3)
        path_entry.bind("<Return>", lambda _e: self.go_typed())

        find_row = tk.Frame(win, bg=DARK_PANEL)
        find_row.pack(fill=tk.X, padx=10, pady=4)
        tk.Label(find_row, text="Search:", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self.search_var = tk.StringVar(master=win)
        self.search_entry = tk.Entry(find_row, textvariable=self.search_var, **entry_style)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8, ipady=3)
        self.hidden_var = tk.BooleanVar(master=win, value=False)
        tk.Checkbutton(
            find_row,
            text="Hidden files",
            variable=self.hidden_var,
            command=self.refresh,
            bg=DARK_PANEL,
            fg=DARK_FG,
            selectcolor=DARK_BG,
            activebackground=DARK_PANEL,
            activeforeground=DARK_FG,
        ).pack(side=tk.RIGHT)

        bottom = tk.Frame(win, bg=DARK_PANEL)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(4, 10))  # packed first: never clipped
        ok_text = {"open": "Open", "open_many": "Open", "save": "Save", "folder": "Choose this folder"}[mode]
        tk.Button(bottom, text=ok_text, command=self.accept, **dict(flat, bg=DARK_ACCENT, fg="white")).pack(side=tk.RIGHT)
        tk.Button(bottom, text="Cancel", command=win.destroy, **flat).pack(side=tk.RIGHT, padx=8)
        self.status = tk.Label(bottom, text="", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8), anchor="w")
        self.type_var = tk.StringVar(master=win, value=self.types[0][0])
        if mode != "folder":
            box = ttk.Combobox(bottom, textvariable=self.type_var, values=[t[0] for t in self.types], state="readonly", width=22)
            box.pack(side=tk.LEFT)
            box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        self.status.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)

        self.name_var = tk.StringVar(master=win, value=initialfile)
        if mode == "save":
            row = tk.Frame(win, bg=DARK_PANEL)
            row.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=4)
            tk.Label(row, text="File name:", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9)).pack(side=tk.LEFT)
            name_entry = tk.Entry(row, textvariable=self.name_var, **entry_style)
            name_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8, ipady=3)
            name_entry.bind("<Return>", lambda _e: self.accept())

        middle = tk.Frame(win, bg=DARK_PANEL)
        middle.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)
        side = tk.Frame(middle, bg=DARK_PANEL)
        side.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
        for name, place in _places(self.folder):
            tk.Button(side, text=name, anchor="w", command=lambda p=place: self.go(p), **flat).pack(fill=tk.X, pady=1)
        self.build_preview(middle)
        bar = ttk.Scrollbar(middle, orient=tk.VERTICAL)
        bar.pack(side=tk.RIGHT, fill=tk.Y)
        tree = self.tree = ttk.Treeview(
            middle,
            columns=("size", "when"),
            style="Picker.Treeview",
            selectmode="extended" if mode == "open_many" else "browse",
            yscrollcommand=bar.set,
        )
        tree.heading("#0", text="Name", anchor="w")
        tree.heading("size", text="Size", anchor="e")
        tree.heading("when", text="Changed", anchor="w")
        tree.column("#0", width=200, minwidth=140, stretch=True)
        tree.column("size", width=90, anchor="e", stretch=False)
        tree.column("when", width=130, stretch=False)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bar.config(command=tree.yview)

        tree.bind("<Double-1>", lambda _e: self.activate())
        tree.bind("<Return>", lambda _e: self.activate())
        tree.bind("<BackSpace>", lambda _e: self.up())
        tree.bind("<<TreeviewSelect>>", lambda _e: self.on_select())
        self.search_entry.bind("<Return>", lambda _e: self.activate(first=True))
        self.search_entry.bind("<Down>", lambda _e: self.focus_list())
        win.bind("<Escape>", lambda _e: self.escape())
        win.bind("<Destroy>", lambda e: self.stop_search() if e.widget is win else None)
        self.search_var.trace_add("write", lambda *_a: self.refresh())
        self.refresh()
        self.search_entry.focus_set()

    # ---- the preview on the right --------------------------------------------------
    PREVIEW_WIDTH = 270
    MAX_IMAGE_BYTES = 6_000_000

    def build_preview(self, parent):
        pane = tk.Frame(parent, bg=DARK_PANEL, width=self.PREVIEW_WIDTH)
        pane.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        pane.pack_propagate(False)
        self.preview_title = tk.Label(pane, text="", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 10, "bold"), anchor="w", justify="left")
        self.preview_title.pack(fill=tk.X, padx=8, pady=(6, 0))
        self.preview_note = tk.Label(
            pane, text="", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8), anchor="w", wraplength=self.PREVIEW_WIDTH - 16
        )
        self.preview_note.pack(fill=tk.X, padx=8, pady=(0, 4))
        self.preview_text = tk.Text(
            pane,
            bg=DARK_BG,
            fg="#b8b8b8",
            relief=tk.FLAT,
            wrap=tk.NONE,
            font=("Consolas", 8),
            state=tk.DISABLED,
            takefocus=0,
            cursor="arrow",
        )
        self.preview_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))
        self.preview_image = tk.Label(pane, bg=DARK_PANEL)
        self.preview_photo = None
        self.preview_job = None

    def show_preview(self, path=None):
        """Fill the pane for `path` (nothing selected: it is emptied)."""
        self.preview_job = None
        info = file_preview.preview(path) if path else None
        text, image = self.preview_text, self.preview_image
        self.preview_photo = None
        image.pack_forget()
        text.configure(state=tk.NORMAL)
        text.delete("1.0", tk.END)
        if info is None:
            self.preview_title.config(text="")
            self.preview_note.config(text="Select a file to see what is in it.")
        else:
            self.preview_title.config(text=info["title"])
            self.preview_note.config(text=info["note"])
            text.insert("1.0", "\n".join(info["lines"]))
            if info["kind"] == "image":
                self.show_image(path)
        text.configure(state=tk.DISABLED)

    def show_image(self, path):
        try:
            if os.path.getsize(path) > self.MAX_IMAGE_BYTES:
                self.preview_note.config(text=self.preview_note.cget("text") + " (too big to preview)")
                return
            photo = tk.PhotoImage(file=path)
            shrink = max(1, -(-photo.width() // (self.PREVIEW_WIDTH - 20)), -(-photo.height() // 300))
            self.preview_photo = photo.subsample(shrink) if shrink > 1 else photo
            self.preview_image.config(image=self.preview_photo)
            self.preview_image.pack(before=self.preview_text, pady=4)
            self.preview_note.config(text=f"{photo.width()} x {photo.height()}, {self.preview_note.cget('text')}")
        except (tk.TclError, OSError):
            self.preview_note.config(text="cannot show this picture")

    def schedule_preview(self):
        """A short wait, so holding the arrow key down the list doesn't read every file it passes."""
        if self.preview_job is not None:
            self.win.after_cancel(self.preview_job)
        e = self.selected()
        self.preview_job = self.win.after(120, lambda p=(e["path"] if e else None): self.show_preview(p))

    # ---- moving about -----------------------------------------------------------
    def go(self, folder):
        self.folder = os.path.abspath(folder)
        if self.search_var.get():
            self.search_var.set("")  # refreshes
        else:
            self.refresh()

    def up(self):
        self.go(os.path.dirname(self.folder))

    def go_typed(self):
        """A path typed in the top box: a folder opens, a file is chosen."""
        path = os.path.abspath(os.path.expanduser(self.path_var.get().strip() or self.folder))
        if os.path.isdir(path):
            self.go(path)
        elif os.path.isfile(path) and self.mode != "folder":
            self.choose(path)
        else:
            self.status.config(text="There is nothing at that path.")

    def focus_list(self):
        rows = self.tree.get_children()
        if rows:
            self.tree.focus_set()
            self.tree.selection_set(rows[0])
            self.tree.focus(rows[0])
        return "break"

    def escape(self):
        if self.search_var.get():
            self.search_var.set("")
        else:
            self.win.destroy()

    # ---- the list -----------------------------------------------------------------
    def patterns(self):
        return next((p for label, p in self.types if label == self.type_var.get()), [])

    def add(self, e):
        icon = "\U0001f4c1 " if e["is_dir"] else "\U0001f4c4 "
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(e["mtime"])) if e["mtime"] else ""
        iid = self.tree.insert("", tk.END, text=icon + e["name"], values=("" if e["is_dir"] else F.size_text(e["size"]), when))
        self.rows[iid] = e

    def stop_search(self):
        if self.job is not None:
            self.win.after_cancel(self.job)
            self.job = None

    def refresh(self):
        self.show_preview(None)
        self.stop_search()
        self.path_var.set(self.folder)
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        term = self.search_var.get().strip()
        options = (self.patterns(), self.hidden_var.get(), self.mode == "folder")
        if term:
            self.found = F.search(self.folder, term, *options)
            self.status.config(text="Searching this folder and below...")
            self.search_step()
            return
        entries, error = F.list_dir(self.folder, *options)
        for e in entries:
            self.add(e)
        self.status.config(text=error or ("" if entries else "Nothing here matches."))

    def search_step(self):
        self.job = None
        end = time.monotonic() + 0.03  # then give the window a turn
        for e in self.found:
            if e is not None:
                self.add(e)
            if time.monotonic() > end:
                self.job = self.win.after(5, self.search_step)
                return
        count = len(self.rows)
        self.status.config(text=f"{count} found" + (" (showing the first ones)" if count >= F.MAX_RESULTS else ""))

    # ---- choosing -----------------------------------------------------------------
    def selected(self):
        picked = self.tree.selection()
        return self.rows.get(picked[0]) if picked else None

    def on_select(self):
        self.schedule_preview()
        e = self.selected()
        if e and not e["is_dir"] and self.mode == "save":
            self.name_var.set(os.path.basename(e["path"]))

    def activate(self, first=False):
        """Double-click or Enter: into a folder, or choose a file. first: Enter in the search box takes the top row."""
        e = self.selected()
        if self.mode == "open_many":
            files = [self.rows[i]["path"] for i in self.tree.selection() if not self.rows[i]["is_dir"]]
            if len(files) > 1 or (files and (e is None or not e["is_dir"])):
                return self.choose_many(files)
        if e is None and first and self.tree.get_children():
            e = self.rows[self.tree.get_children()[0]]
        if e is None:
            return
        if e["is_dir"]:
            self.go(e["path"])
        else:
            self.choose(e["path"])

    def accept(self):
        e = self.selected()
        if self.mode == "folder":
            self.choose(e["path"] if e else self.folder)
        elif self.mode in ("open", "open_many"):
            self.activate(first=bool(self.search_var.get().strip()))
        else:
            name = os.path.expanduser(self.name_var.get().strip())
            if not name:
                if e and e["is_dir"]:
                    self.go(e["path"])
                else:
                    self.status.config(text="Type a file name.")
                return
            path = os.path.join(self.folder, name)
            if os.path.isdir(path):
                self.go(path)
                self.name_var.set("")
                return
            self.choose(os.path.abspath(F.with_extension(path, self.extension)))

    def choose_many(self, paths):
        global _last_folder
        _last_folder = os.path.dirname(paths[0])
        self.result = tuple(paths)
        self.win.destroy()

    def choose(self, path):
        global _last_folder
        if self.mode == "open_many":  # a path typed in the box: the one file
            return self.choose_many([path])
        if self.mode == "save" and os.path.exists(path):
            if not messagebox.askyesno("Replace the file?", f"{os.path.basename(path)} already exists. Replace it?", parent=self.win):
                return
        _last_folder = path if self.mode == "folder" else os.path.dirname(path)
        self.result = path
        self.win.destroy()
