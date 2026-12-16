# Blockliner: ui_needs.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Tools > Project Needs...: the extensions (later engines) a project says it needs, and the note shown when a project
with unmet needs is opened. The list itself is pure (project_needs.py) and saved with the project; nothing here ever
installs or switches on an extension."""

import tkinter as tk
from tkinter import messagebox, ttk

import extensions as X
import project_needs as N
from ui_common import DARK_BG, DARK_FG, DARK_PANEL


class NeedsMixin:
    def project_needs(self):
        return N.clean(self.workspaces[self.active_ws_index].get("needs"))

    def set_project_needs(self, needs):
        ws = self.workspaces[self.active_ws_index]
        needs = N.clean(needs)
        if needs == N.clean(ws.get("needs")):
            return False
        ws["needs"] = needs
        self.mark_active_tab_dirty()
        return True

    def extension_ids(self):
        """(installed ids, switched-on ids) of the extensions this Blockliner has."""
        found = getattr(self, "_ext_all", None) or []
        installed = {e["manifest"]["id"] for e in found if e.get("manifest")}
        enabled = {e["manifest"]["id"] for e in X.active(found, self.settings)}
        return installed, enabled

    def unmet_project_needs(self):
        installed, enabled = self.extension_ids()
        return N.unmet(self.project_needs(), installed, enabled)

    def check_project_needs(self):
        """After opening a project: say what it needs and this Blockliner lacks. Returns the unmet list."""
        missing = self.unmet_project_needs()
        if missing:
            messagebox.showinfo("This project needs more", N.open_message(missing), parent=self)
        return missing

    def project_needs_dialog(self):
        win = tk.Toplevel(self)
        win.title("Project Needs")
        win.configure(bg=DARK_PANEL)
        win.geometry("620x460")
        win.transient(self)
        tk.Label(
            win,
            text="What this project needs besides Blockliner",
            bg=DARK_PANEL,
            fg=DARK_FG,
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill=tk.X, padx=14, pady=(12, 2))
        tk.Label(
            win,
            text="Most projects need nothing. List an extension here when the project only works with it (for example one that "
            "reads a file format), so whoever opens the project is told. Saved with the project; Blockliner never installs "
            "anything from this list.",
            bg=DARK_PANEL,
            fg="#aaaaaa",
            font=("Segoe UI", 9),
            wraplength=590,
            justify=tk.LEFT,
            anchor="w",
        ).pack(fill=tk.X, padx=14)
        box = tk.Listbox(win, bg=DARK_BG, fg=DARK_FG, font=("Consolas", 10), relief=tk.FLAT, activestyle="none", height=8)
        box.pack(fill=tk.BOTH, expand=True, padx=14, pady=8)
        rows = []

        def fill():
            rows[:] = self.project_needs()
            installed, enabled = self.extension_ids()
            box.delete(0, tk.END)
            for need in rows:
                state = N.status(need, installed, enabled)
                mark = "✓" if state == "ok" else "✗"
                box.insert(tk.END, f"{mark} {N.describe(need, state).splitlines()[0]}")
            if not rows:
                box.insert(tk.END, "(nothing: this project needs only Blockliner)")

        add_row = tk.Frame(win, bg=DARK_PANEL)
        add_row.pack(fill=tk.X, padx=14)
        for column, title in enumerate(("Kind", "Id (pick an installed one or type author/name)", "Where to get it (optional)")):
            tk.Label(add_row, text=title, bg=DARK_PANEL, fg="#aaaaaa", font=("Segoe UI", 8), anchor="w").grid(
                row=0, column=column, sticky="w", padx=(0, 6)
            )
        add_row.columnconfigure(2, weight=1)
        kinds = dict(N.KINDS)
        kind_var = tk.StringVar(master=win, value=kinds["extension"])
        ttk.Combobox(add_row, textvariable=kind_var, values=list(kinds.values()), state="readonly", width=10).grid(
            row=1, column=0, sticky="w", padx=(0, 6)
        )
        id_var, hint_var = tk.StringVar(master=win), tk.StringVar(master=win)
        entry_style = dict(bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, font=("Consolas", 10))
        id_box = ttk.Combobox(add_row, textvariable=id_var, values=sorted(self.extension_ids()[0]), width=30)
        id_box.grid(row=1, column=1, sticky="w", padx=(0, 6))
        tk.Entry(add_row, textvariable=hint_var, width=24, **entry_style).grid(row=1, column=2, sticky="we", ipady=3)
        status = tk.Label(win, text="", bg=DARK_PANEL, fg="#e0a000", font=("Segoe UI", 9), anchor="w")
        status.pack(fill=tk.X, padx=14)

        def add():
            kind = next((k for k, v in N.KINDS if v == kind_var.get()), "extension")
            why = N.id_problem(kind, id_var.get())
            if why:
                status.config(text=why)
                return False
            self.set_project_needs(rows + [{"kind": kind, "id": id_var.get().strip(), "hint": hint_var.get()}])
            id_var.set("")
            hint_var.set("")
            status.config(text="")
            fill()
            return True

        def remove():
            picked = box.curselection()
            if not picked or not rows:
                return False
            del rows[picked[0]]
            self.set_project_needs(rows)
            fill()
            return True

        buttons = tk.Frame(win, bg=DARK_PANEL)
        buttons.pack(fill=tk.X, padx=14, pady=10)
        flat = dict(bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=12, pady=4)
        tk.Button(buttons, text="Add", command=add, **flat).pack(side=tk.LEFT)
        tk.Button(buttons, text="Remove selected", command=remove, **flat).pack(side=tk.LEFT, padx=6)
        tk.Button(buttons, text="Close", command=win.destroy, **flat).pack(side=tk.RIGHT)
        win.bind("<Escape>", lambda _e: win.destroy())
        fill()
        win.id_box = id_box
        win.box, win.kind_var, win.id_var, win.hint_var, win.add, win.remove, win.status = (
            box,
            kind_var,
            id_var,
            hint_var,
            add,
            remove,
            status,
        )
        return win
