# Blockliner: ui_runconfig.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A project's own run command: the settings window, the approval question, and Run with Project Command.

See run_config.py for what the command is and where it runs. The command is saved in the project file, so a command
that arrived with a file you opened is asked about before it runs the first time on this computer."""

import os
import tkinter as tk
from tkinter import messagebox
import ui_filepicker as filedialog

import export_helpers
import portable
import run_config
from ui_common import DARK_ACCENT, DARK_BG, DARK_FG, DARK_PANEL, LANGUAGE_EXTENSIONS


class RunConfigMixin:
    def project_run_config(self):
        return run_config.clean(self.workspaces[self.active_ws_index].get("run_config"))

    def set_project_run_config(self, config):
        """Save the command with the project (an empty one removes it). What you typed yourself needs no approval."""
        ws = self.workspaces[self.active_ws_index]
        config = run_config.clean(config)
        if config == run_config.clean(ws.get("run_config")):
            return False
        ws["run_config"] = config
        if config:
            self.settings["run_command_ok"] = run_config.approve(self.settings.get("run_command_ok"), config)
            self.save_app_settings()
        self.mark_active_tab_dirty()
        return True

    def project_folder(self):
        """The folder the project file is saved in, or "" for a project that was never saved."""
        path = self.workspaces[self.active_ws_index].get("filepath")
        return os.path.dirname(os.path.abspath(path)) if path else ""

    def followed_root(self):
        follow = getattr(self, "_follow", None)
        return follow["folder"] if follow else None

    def run_location_text(self, config):
        """Where the command will run, in words (for the dialog and the approval question)."""
        named = run_config.named_folder(config, self.project_folder())
        if named:
            return f"in {named}"
        if self.followed_root():
            return f"in the linked folder, {self.followed_root()}"
        return "in a temporary folder that holds this project's generated files (BLOCKLINER_PROJECT_DIR is the project's own folder)"

    def custom_run_spec(self):
        """(spec, error): what ProgramRun needs to start the command, or (None, why not). Called for every run, so Run
        again uses the project as it is then."""
        config = self.project_run_config()
        if not config:
            return None, "This project has no run command yet (Run > Run Command...)."
        project_dir = self.project_folder()
        named = run_config.named_folder(config, project_dir)
        if named:
            if not os.path.isdir(named):
                return None, f"The folder for the run command does not exist: {named}"
            return {
                "command": config["command"],
                "cwd": named,
                "files": None,
                "env": run_config.environment(os.environ, project_dir or named, named),
            }, ""
        root = self.followed_root()
        if root:
            waiting = self.follow_flush()
            note = (
                f"({len(waiting)} edited file{'s are' if len(waiting) != 1 else ' is'} not written to the folder yet.)\n" if waiting else ""
            )
            return {
                "command": config["command"],
                "cwd": root,
                "files": None,
                "env": run_config.environment(os.environ, root, root),
                "note": note,
            }, ""
        self.sync_active_tab_state()
        infos = []
        for tab in self.tabs:
            language = tab.get("language")
            code = ""
            try:
                with self._language_scope(language):
                    code = portable.strip_portable(self.generate_code_for_tab(tab, language), self.get_comment_token(language)).strip()
            except Exception:
                code = ""
            infos.append({"title": tab.get("title"), "followed": tab.get("followed"), "language": language, "code": code})
        files = run_config.plan_files(infos, lambda lang: export_helpers.file_ending(lang, LANGUAGE_EXTENSIONS))
        if not files:
            return None, "No file of this project has code yet, so there is nothing to put in the run folder."
        return {
            "command": config["command"],
            "cwd": None,
            "files": files,
            "env": run_config.environment(os.environ, project_dir, ""),
        }, ""

    def confirm_run_command(self, config):
        """True when this exact command may run: approved before on this computer, or the user says so now."""
        if run_config.is_approved(self.settings.get("run_command_ok"), config):
            return True
        if not messagebox.askyesno(
            "Run this command?",
            "This project is set to run:\n\n"
            f"    {config['command']}\n\n"
            f"{self.run_location_text(config)}.\n\n"
            "The command is saved in the project file. If the project came from someone else, make sure you trust it: "
            "a command can do anything you can.\n\n"
            "Run it, and don't ask again for this exact command on this computer?",
        ):
            return False
        self.settings["run_command_ok"] = run_config.approve(self.settings.get("run_command_ok"), config)
        self.save_app_settings()
        return True

    def run_custom_command(self):
        """Run > Run with Project Command: the project's own command in the usual output window."""
        config = self.project_run_config()
        if not config:
            return self.run_config_dialog(run_after=True)
        if not self.confirm_run_command(config):
            return None
        from ui_runwindow import RunView

        view = RunView(self, None, self.settings.get("python_command", "python3"), get_command=self.custom_run_spec)
        self.__dict__.setdefault("_run_views", []).append(view)
        return view

    def run_config_dialog(self, run_after=False):
        win = tk.Toplevel(self)
        win.title("Run command")
        win.geometry("600x470")
        win.configure(bg=DARK_PANEL)
        win.transient(self)
        current = self.project_run_config()
        tk.Label(win, text="How this project is started", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 12, "bold")).pack(
            anchor="w", padx=14, pady=(12, 2)
        )
        tk.Label(
            win,
            text="Run in Blockliner uses Blockliner's own Python. If your project starts another way, type that here: "
            "it is saved with the project and used by Run > Run with Project Command.",
            bg=DARK_PANEL,
            fg="#aaaaaa",
            justify="left",
            wraplength=560,
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14)
        entry_style = dict(bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, font=("Consolas", 10))
        tk.Label(win, text="Command", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
        command_var = tk.StringVar(master=win, value=current.get("command", ""))
        command_entry = tk.Entry(win, textvariable=command_var, **entry_style)
        command_entry.pack(fill=tk.X, padx=14, ipady=4)
        tk.Label(win, text="Folder to run in (optional)", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 9, "bold")).pack(
            anchor="w", padx=14, pady=(10, 2)
        )
        folder_row = tk.Frame(win, bg=DARK_PANEL)
        folder_row.pack(fill=tk.X, padx=14)
        folder_var = tk.StringVar(master=win, value=current.get("folder", ""))
        tk.Entry(folder_row, textvariable=folder_var, **entry_style).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)

        def browse():
            picked = filedialog.askdirectory(parent=win, title="Folder to run the command in", initialdir=self.project_folder() or None)
            if picked:
                folder_var.set(picked)

        tk.Button(folder_row, text="Browse...", command=browse, bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=10).pack(
            side=tk.LEFT, padx=(6, 0)
        )
        status = tk.Label(win, text="", bg=DARK_PANEL, fg="#e0a000", font=("Segoe UI", 9), anchor="w", justify="left", wraplength=560)
        status.pack(fill=tk.X, padx=14, pady=(8, 0))
        tk.Label(
            win,
            text="Examples\n"
            "    source venv/bin/activate && python gui.py\n"
            "    venv/bin/python main.py --debug\n"
            "    $BLOCKLINER_PROJECT_DIR/venv/bin/python gui.py\n"
            "    npm start\n\n"
            "Where it runs: in the folder above if you give one (Blockliner writes nothing into it); otherwise in the linked\n"
            "folder if you have linked one; otherwise in a temporary folder holding this project's files side by side, with\n"
            "BLOCKLINER_PROJECT_DIR set to the folder the project is saved in. It runs through bash (cmd on Windows),\n"
            "with Stop and an input box. Only run commands you trust.",
            bg=DARK_PANEL,
            fg="#888888",
            justify="left",
            font=("Consolas", 9),
        ).pack(anchor="w", padx=14, pady=(6, 0))

        def save(run=False):
            why = run_config.problem(command_var.get(), folder_var.get())
            if why:
                status.config(text=why)
                return False
            self.set_project_run_config({"command": command_var.get(), "folder": folder_var.get()})
            win.destroy()
            if run:
                self.run_custom_command()
            return True

        def remove():
            self.set_project_run_config({})
            win.destroy()

        row = tk.Frame(win, bg=DARK_PANEL)
        row.pack(side=tk.BOTTOM, fill=tk.X, padx=14, pady=12)
        flat = dict(
            bg=DARK_BG, fg=DARK_FG, relief=tk.FLAT, cursor="hand2", padx=12, pady=4, activebackground="#555555", activeforeground="white"
        )
        tk.Button(row, text="Save and run", command=lambda: save(True), **dict(flat, bg=DARK_ACCENT, fg="white")).pack(side=tk.LEFT)
        tk.Button(row, text="Save", command=save, **flat).pack(side=tk.LEFT, padx=6)
        tk.Button(row, text="Remove", command=remove, **flat).pack(side=tk.LEFT)
        tk.Button(row, text="Cancel", command=win.destroy, **flat).pack(side=tk.RIGHT)
        win.bind("<Escape>", lambda _e: win.destroy())
        command_entry.focus_set()
        win.command_var, win.folder_var, win.save, win.remove = command_var, folder_var, save, remove
        win.status = status
        if run_after and not current:
            win.title("Run command - set it, then it runs")
        return win
