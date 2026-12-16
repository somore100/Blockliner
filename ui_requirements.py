# Blockliner: ui_requirements.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The project's list of required packages: kept with the project, installed before a run, edited in a dialog."""

import tkinter as tk
import ui_filepicker as filedialog

import requirements
from ui_common import DARK_ACCENT, DARK_BG, DARK_FG, DARK_PANEL


class RequirementsMixin:
    def project_requirements(self):
        return requirements.clean(self.workspaces[self.active_ws_index].get("requirements"))

    def set_project_requirements(self, items):
        ws = self.workspaces[self.active_ws_index]
        items = requirements.clean(items)
        if items == requirements.clean(ws.get("requirements")):
            return False
        ws["requirements"] = items
        self.mark_active_tab_dirty()
        return True

    def add_project_requirement(self, package):
        """Add one package to the list (False when it is already there or not a valid entry)."""
        before = self.project_requirements()
        merged = requirements.merge(before, [package])
        return merged != before and self.set_project_requirements(merged)

    def detect_requirements(self):
        """Packages the project's Python files import that pip could supply."""
        files, _entry = self.project_run_files()
        own = {name[:-3].split("/")[-1] for name in files} | {name.split("/")[0] for name in files if "/" in name}
        return requirements.detect(list(files.values()), own)

    def requirements_dialog(self):
        win = tk.Toplevel(self)
        win.title("Project requirements")
        win.geometry("460x420")
        win.configure(bg=DARK_PANEL)
        win.transient(self)
        tk.Label(win, text="Packages this project needs", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 12, "bold")).pack(
            anchor="w", padx=14, pady=(12, 2)
        )
        tk.Label(
            win,
            text="One per line, like requirements.txt (requests, numpy>=1.24). Run installs what is missing\n"
            "into Blockliner's own environment first.",
            bg=DARK_PANEL,
            fg="#aaaaaa",
            justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14)
        box = tk.Text(win, height=12, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, font=("Consolas", 10), relief=tk.FLAT)
        box.pack(fill=tk.BOTH, expand=True, padx=14, pady=8)
        box.insert("1.0", requirements.to_text(self.project_requirements()))
        status = tk.Label(win, text="", bg=DARK_PANEL, fg="#e0a000", font=("Segoe UI", 9), anchor="w", justify="left")
        status.pack(fill=tk.X, padx=14)

        def entries():
            good, bad = requirements.parse_text(box.get("1.0", tk.END))
            status.config(text=("Not a package name, left out: " + ", ".join(bad[:4])) if bad else "")
            return good

        def find():
            found = self.detect_requirements()
            current = entries()
            new = [p for p in found if requirements.package_name(p).lower() not in {requirements.package_name(c).lower() for c in current}]
            if new:
                box.delete("1.0", tk.END)
                box.insert("1.0", requirements.to_text(requirements.merge(current, new)))
                status.config(text="Added from the code: " + ", ".join(new), fg="#4ec9b0")
            else:
                status.config(text="No other packages found in the code's imports.", fg="#4ec9b0")

        def export():
            path = filedialog.asksaveasfilename(
                parent=win,
                defaultextension=".txt",
                initialfile="requirements.txt",
                filetypes=[("Text", "*.txt"), ("All Files", "*.*")],
                title="Export requirements.txt",
            )
            if path:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(requirements.to_text(entries()))

        def save():
            good = entries()
            self.set_project_requirements(good)
            win.destroy()

        row = tk.Frame(win, bg=DARK_PANEL)
        row.pack(fill=tk.X, padx=14, pady=(4, 12))
        flat = dict(
            bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=10, pady=3, activebackground="#555555", activeforeground="white"
        )
        tk.Button(row, text="Find in code", command=find, **flat).pack(side=tk.LEFT)
        tk.Button(row, text="Export requirements.txt…", command=export, **flat).pack(side=tk.LEFT, padx=6)
        tk.Button(row, text="Save", command=save, bg=DARK_ACCENT, fg="white", relief=tk.FLAT, padx=14, pady=3).pack(side=tk.RIGHT)
        tk.Button(row, text="Cancel", command=win.destroy, **flat).pack(side=tk.RIGHT, padx=6)
        win._box, win._status, win._save = box, status, save
        box.focus_set()
        return win
