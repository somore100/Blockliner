# Blockliner: ui_selfcheck.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Help > Self-check...: the checks of self_check.py in a window, with Copy for a bug report."""

import ui_stacking
import tkinter as tk
from tkinter import ttk  # noqa: F401  (kept for the theme's styles)

import self_check
import ui_uinode
from ui_common import DARK_FG, DARK_PANEL


class SelfCheckMixin:
    def self_check_context(self):
        return self_check.Context(
            languages_path=self.languages_path,
            ui_packs_root=ui_uinode.UI_PACKS_ROOT,
            python_command=str(self.settings.get("python_command") or "python3"),
            app=self,
        )

    def show_self_check(self, start=True):
        win = getattr(self, "_selfcheck_win", None)
        if win is not None and win.winfo_exists():
            ui_stacking.bring_forward(self, win)
            return win
        win = tk.Toplevel(self)
        self._selfcheck_win = win
        win.title("Self-check")
        win.geometry("860x560")
        win.configure(bg=DARK_PANEL)
        win.transient(self)

        bar = tk.Frame(win, bg=DARK_PANEL)
        bar.pack(side=tk.BOTTOM, fill=tk.X, padx=12, pady=10)
        body = tk.Frame(win, bg=DARK_PANEL)
        body.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 0))
        scroll = tk.Scrollbar(body)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        text = tk.Text(
            body, bg="#1e1e1e", fg=DARK_FG, font=("Consolas", 10), wrap=tk.WORD, relief=tk.FLAT, padx=12, pady=10, yscrollcommand=scroll.set
        )
        text.pack(fill=tk.BOTH, expand=True)
        scroll.config(command=text.yview)
        text.tag_configure("ok", foreground="#4ec9b0")
        text.tag_configure("fail", foreground="#ff6b6b")
        text.tag_configure("skip", foreground="#999999")
        text.tag_configure("head", foreground="#888888")
        text.tag_configure("note", foreground="#dcdcaa")
        win.self_check_text = text

        flat = dict(bg="#3a3a3a", fg=DARK_FG, relief=tk.FLAT, cursor="hand2", font=("Segoe UI", 9), padx=12, pady=4)
        win.run_btn = tk.Button(bar, text="Run again", command=lambda: self.run_self_check(win), **flat)
        win.run_btn.pack(side=tk.LEFT)
        win.copy_btn = tk.Button(bar, text="Copy result", command=lambda: self._self_check_copy(win), **flat)
        win.copy_btn.pack(side=tk.LEFT, padx=8)
        tk.Label(
            bar,
            text="Looks at this very build: bundled files, packs, the designer, running Python.",
            bg=DARK_PANEL,
            fg="#888888",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT, padx=10)
        tk.Button(bar, text="Close", command=win.destroy, **flat).pack(side=tk.RIGHT)
        win.bind("<Escape>", lambda _e: win.destroy())
        win.self_check_results = []
        if start:
            win.after(100, lambda: self.run_self_check(win))
        return win

    def run_self_check(self, win):
        """One check at a time, so the window shows which one is running."""
        if getattr(win, "self_check_running", False) or not win.winfo_exists():
            return
        win.self_check_running = True
        text, ctx = win.self_check_text, self.self_check_context()
        win.run_btn.config(state=tk.DISABLED)
        text.config(state=tk.NORMAL)
        text.delete("1.0", tk.END)
        for line in self_check.describe(ctx):
            text.insert(tk.END, line + "\n", "head")
        text.insert(tk.END, "\n")
        win.self_check_results = []
        todo = list(self_check.CHECKS)

        def step():
            if not win.winfo_exists():
                return
            if not todo:
                return finish()
            name, fn = todo.pop(0)
            mark = text.index(tk.END)
            text.insert(tk.END, f"...   {name}\n", "head")
            text.see(tk.END)
            win.update_idletasks()
            status, detail = self_check.run_one(fn, ctx)
            text.delete(f"{mark} linestart", f"{mark} lineend + 1c")
            label = {"ok": "PASS", "fail": "FAIL", "skip": "skip"}[status]
            text.insert(f"{mark} linestart", f"{label}  {name}: {detail}\n", status)
            win.self_check_results.append((name, status, detail))
            win.after(5, step)

        def finish():
            results = win.self_check_results
            failed = [n for n, s, _d in results if s == "fail"]
            text.insert(
                tk.END,
                "\n"
                + (
                    f"{len(failed)} check{'s' if len(failed) != 1 else ''} failed. Copy the result and send it with your bug report.\n"
                    if failed
                    else "Everything checked is fine.\n"
                ),
                "fail" if failed else "ok",
            )
            text.see(tk.END)
            win.self_check_running = False
            win.run_btn.config(state=tk.NORMAL)

        step()

    def _self_check_copy(self, win):
        ctx = self.self_check_context()
        results = win.self_check_results or []
        self.clipboard_clear()
        self.clipboard_append(self_check.report(ctx, results))
        win.copy_btn.config(text="Copied")
        win.after(1500, lambda: win.copy_btn.winfo_exists() and win.copy_btn.config(text="Copy result"))
