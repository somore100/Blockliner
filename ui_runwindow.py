# Blockliner: ui_runwindow.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The "Run in Blockliner" window: the program runs in its own process (program_runner.py),
its output streams in as it is printed, a line box answers input(), and Stop ends it."""

import os
import tkinter as tk
from tkinter import messagebox

import app_paths
import dep_install
import error_locations
import program_runner
from ui_common import DARK_ACCENT, DARK_BG, DARK_FG, DARK_PANEL

TICK_MS = 40
CHARS_PER_TICK = 20000  # a flood of output is drawn in slices so the window stays usable
KEEP_CHARS = 400000  # the oldest output is dropped beyond this
MAX_INSTALLS = 6  # packages one press of Run may install before it stops asking
INSTALL_MODES = [("ask", "Ask first"), ("always", "Install automatically"), ("never", "Never")]


def env_folder():
    return os.path.join(app_paths.data_root(), "run_env")


class RunView:
    """One output window and the run behind it."""

    def __init__(self, app, get_code, python_command, cwd=None, get_project=None, get_command=None):
        self.app = app
        self.get_command = get_command  # the project's own run command: () -> (spec, error), see ui_runconfig
        self.get_code = get_code
        self.get_project = get_project  # whole-project run: () -> (files, entry), or None for one file
        self.python_command = python_command
        self.cwd = cwd
        self.run = None
        self.status_text = ""
        self.job = None
        self.err_text = ""
        self.run_from, self.link_count = "1.0", 0  # where this run's output starts; how many places were made links
        self.ran_code, self.ran_files, self.ran_tabs = None, None, {}  # what ran, and from which tabs (errors point back)
        self.tried = []  # packages already installed (or refused) during this Run
        self._install = None
        self.win = tk.Toplevel(app)
        self.win.title(self._title())
        self.win.geometry("760x540")
        self.win.configure(bg=DARK_BG)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.bind("<Escape>", lambda _e: self.stop())

        header = tk.Frame(self.win, bg=DARK_ACCENT, height=40)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        tk.Label(header, text="▶ Program Output", bg=DARK_ACCENT, fg="white", font=("Segoe UI", 12, "bold")).pack(side=tk.LEFT, padx=15)
        self.status = tk.Label(header, text="", bg=DARK_ACCENT, fg="white", font=("Segoe UI", 10))
        self.status.pack(side=tk.LEFT, padx=8)
        self.again_btn = self._button(header, "↻ Run again", self.again)
        self.again_btn.pack(side=tk.RIGHT, padx=(0, 10), pady=6)
        self.stop_btn = self._button(header, "■ Stop", self.stop, bg="#c0392b")
        self.stop_btn.pack(side=tk.RIGHT, padx=6, pady=6)
        self.copy_btn = self._button(header, "⧉ Copy", self.copy)
        self.copy_btn.pack(side=tk.RIGHT, pady=6)

        bottom = tk.Frame(self.win, bg=DARK_PANEL)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Label(bottom, text="Answer for input():", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 9)).pack(
            side=tk.LEFT, padx=(10, 6), pady=6
        )
        self.entry = tk.Entry(bottom, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG, relief=tk.FLAT, font=("Consolas", 10))
        self.entry.pack(side=tk.LEFT, fill=tk.X, expand=True, pady=6)
        self.entry.bind("<Return>", lambda _e: self.send())
        self.send_btn = self._button(bottom, "Send", self.send)
        self.send_btn.pack(side=tk.LEFT, padx=10, pady=6)

        # After a run that ended with an error, and only when a provider is chosen in Settings > AI.
        self.ai_bar = tk.Frame(self.win, bg=DARK_PANEL)
        self.ask_btn = self._button(self.ai_bar, "Ask the AI Companion about this error", self.ask_ai, bg=DARK_ACCENT)
        self.ask_btn.pack(side=tk.LEFT, padx=(10, 8), pady=6)
        tk.Label(
            self.ai_bar,
            text="Sends the end of the error text (and your project as Settings > AI allows).",
            bg=DARK_PANEL,
            fg="#888888",
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT)

        body = tk.Frame(self.win, bg=DARK_BG)
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.body = body
        bar = tk.Scrollbar(body)
        bar.pack(side=tk.RIGHT, fill=tk.Y)
        self.text = tk.Text(
            body,
            bg="#1e1e1e",
            fg="#00ff00",
            font=("Consolas", 10),
            padx=12,
            pady=12,
            wrap=tk.WORD,
            yscrollcommand=bar.set,
            state=tk.DISABLED,
        )
        self.text.pack(fill=tk.BOTH, expand=True)
        bar.config(command=self.text.yview)
        # a disabled text takes no focus by itself: without this, Ctrl+C on a selection does nothing
        self.text.bind("<Button-1>", lambda _e: self.text.focus_set(), add="+")
        self.text.tag_config("err", foreground="#ff5555")
        self.text.tag_config("typed", foreground="#9cdcfe")
        self.text.tag_config("note", foreground="#888888")
        self.text.tag_config("place", foreground="#6cb6ff", underline=True)
        self.begin()

    def _title(self):
        if self.get_command is not None:
            import run_config

            return "Program Output - " + run_config.summary(self.app.project_run_config())
        if self.get_project is not None:
            files, entry = self.get_project()
            if files:
                return program_runner.project_title(entry, len(files))
        try:
            tab = self.app.tabs[self.app.active_tab_index]
            return program_runner.run_title(tab.get("title"), len(self.app.all_function_nodes(tab)))
        except (AttributeError, IndexError, KeyError, TypeError):
            return "Program Output"

    def _button(self, parent, label, command, bg=DARK_BG):
        return tk.Button(
            parent,
            text=label,
            command=command,
            bg=bg,
            fg="white",
            relief=tk.FLAT,
            cursor="hand2",
            activebackground="#555555",
            activeforeground="white",
            font=("Segoe UI", 9),
            padx=10,
            pady=2,
        )

    # ---- the run -----------------------------------------------------------------------
    def begin_command(self, retry=False):
        """Start the project's own command (see ui_runconfig); nothing here is Python-specific."""
        spec, why = self.get_command()
        self._add("\n— running again —\n" if retry else "", "note")
        if not retry:
            self._clear()
        self.err_text = ""
        self.hide_ai()
        self.got_output = False
        self.ran_code = None
        self.ran_files, self.ran_tabs = None, {}
        self.run_from = self.text.index("end-1c")
        if spec is None:
            self._add(f"❌ {why}\n", "err")
            self._state(False, "Could not start")
            return
        self._add(f"$ {spec['command']}\n{spec.get('note', '')}", "note")
        self.run = program_runner.ProgramRun(
            "", self.python_command, cwd=spec["cwd"], files=spec["files"], command=spec["command"], env=spec["env"]
        )
        try:
            self.run.start()
        except program_runner.RunnerError as e:
            self.run = None
            self._add(f"❌ {e}\n", "err")
            self._state(False, "Could not start")
            return
        self._state(True, "Running…")
        self.entry.focus_set()
        self.job = self.win.after(TICK_MS, self.tick)

    def begin(self, retry=False, skip_reqs=False):
        if self.get_command is not None:
            return self.begin_command(retry)
        if not retry and not skip_reqs and self.check_requirements():
            return  # the project's packages are being looked at; begin() comes back
        files, entry = self.get_project() if self.get_project is not None else (None, None)
        code = files[entry] if files else (self.get_code() if self.get_code else "")
        if retry:
            self._add("\n— running again —\n", "note")
        elif not skip_reqs:  # (after the requirements check the log is kept and `tried` was reset)
            self._clear()
            self.tried = []
        self.err_text = ""
        self.hide_ai()
        self.got_output = False
        self.run_from = self.text.index("end-1c")
        self.ran_code = None if files else code
        self.ran_files = files
        # which tab each file came from, as it was when the run started (errors are pointed at these, ui_errorpoint)
        if files:
            self.ran_tabs = dict(getattr(self.app, "_last_run_tabs", {}))
        else:
            tabs = getattr(self.app, "tabs", None)
            self.ran_tabs = {program_runner.PROGRAM_NAME: tabs[self.app.active_tab_index]} if tabs else {}
        if not code:
            self._add("Nothing to run: generate some code first.\n", "note")
            self._state(False, "")
            return
        self.run = program_runner.ProgramRun(
            code, self.python_command, cwd=self.cwd, exe=dep_install.env_python(env_folder()), files=files, entry=entry
        )
        try:
            self.run.start()
        except program_runner.RunnerError as e:
            self.run = None
            self._add(f"❌ {e}\n", "err")
            self._state(False, "Could not start")
            return
        self._state(True, "Running…")
        self.entry.focus_set()
        self.job = self.win.after(TICK_MS, self.tick)

    def again(self):
        if self.run is None or not self.run.running:
            self.begin()

    def stop(self):
        if self.run is not None and self.run.running:
            self.run.stop()
            self.status.config(text="Stopping…")

    def send(self):
        if self.run is None or not self.run.running:
            return
        line = self.entry.get()
        if self.run.send_line(line):
            self._add(line + "\n", "typed")
            self.entry.delete(0, tk.END)

    def close(self):
        if self.job is not None:
            try:
                self.win.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None
        if self.run is not None:
            self.run.stop(force=True)
            self.run.cleanup()
            self.run = None
        self.win.destroy()

    # ---- drawing -----------------------------------------------------------------------
    def tick(self):
        self.job = None
        if self.run is None or not self.win.winfo_exists():
            return
        budget, ended = CHARS_PER_TICK, None
        while budget > 0:
            try:
                kind, payload = self.run.events.get_nowait()
            except Exception:
                break
            if kind == "end":
                ended = payload
                break
            if kind == "err":
                self.err_text = (self.err_text + payload)[-20000:]
            self._add(payload, "err" if kind == "err" else "")
            self.got_output = True
            budget -= len(payload)
        if ended is not None:
            self.finish(ended)
            return
        self.job = self.win.after(TICK_MS, self.tick)

    def finish(self, code):
        run = self.run
        if run.stopped:
            self._add("\n■ Stopped.\n", "note")
            label = "Stopped"
        elif code == 0:
            self._add(("\n" if self.got_output else "") + ("✓ Finished.\n" if self.got_output else "✓ Program ran (no output).\n"), "note")
            label = "Finished"
        else:
            self._add(f"\n❌ The program stopped with an error (exit code {code}).\n", "err")
            label = f"Exit code {code}"
        run.cleanup()
        self.run = None
        self._state(False, label)
        if (code != 0 or self.err_text) and not run.stopped and self.get_command is None:
            self.link_errors(stopped=code != 0)
        if code != 0 and not run.stopped:
            self.offer_ai()
        if code != 0 and not run.stopped and self.get_command is None:
            if not self.offer_install():
                self.offer_syntax_fix()

    # ---- errors that point back at the blocks -----------------------------------------------------
    def link_errors(self, stopped=True):
        """Make each place of the program's own code in the output clickable (`File "...", line N` of a traceback,
        `name:N:` of a warning); it goes to that node and block. When the program stopped, end with a line that goes to
        the last of them: where it stopped."""
        if not self.ran_tabs or not hasattr(self.app, "point_at_error"):
            return
        base = self.run_from  # only this run's output: an earlier run's places already are links
        text = self.text.get(base, "end-1c")
        hits = error_locations.own(error_locations.find(text), self.ran_tabs)
        for hit in hits:
            self.link_count += 1
            self._make_link(f"place{self.link_count}", f"{base} + {hit.start} chars", f"{base} + {hit.end} chars", hit.file, hit.line)
        if hits and stopped:
            last = hits[-1]
            where = "" if len(self.ran_tabs) == 1 else f"{last.file}, "
            start = self.text.index("end-1c")
            self._add(f"\n\U0001f4cd Show where it stopped: {where}line {last.line}\n", "note")
            self.text.tag_delete("place_last")  # (and its click binding: an earlier run's line)
            self._make_link("place_last", f"{start} + 1 chars", "end-1c", last.file, last.line)

    def _make_link(self, tag, start, end, file, line):
        self.text.tag_add(tag, start, end)
        self.text.tag_add("place", start, end)
        self.text.tag_bind(tag, "<Button-1>", lambda _e, f=file, n=line: self.app.point_at_error(self, f, n))
        self.text.tag_bind(tag, "<Enter>", lambda _e: self.text.config(cursor="hand2"))
        self.text.tag_bind(tag, "<Leave>", lambda _e: self.text.config(cursor=""))

    # ---- ask the AI Companion -------------------------------------------------------------
    def offer_ai(self):
        if not (hasattr(self.app, "companion_on") and self.app.companion_on()):
            return False
        self.ai_bar.pack(side=tk.BOTTOM, fill=tk.X, before=self.body)
        return True

    def hide_ai(self):
        self.ai_bar.pack_forget()

    def ask_ai(self):
        return self.app.ask_companion_about_error(self)

    # ---- a plain syntax mistake ------------------------------------------------------------
    def offer_syntax_fix(self):
        """The program died on a SyntaxError: when the mistake is a mechanical one, show before/after and ask."""
        if "SyntaxError" not in self.err_text and "IndentationError" not in self.err_text and "TabError" not in self.err_text:
            return False
        if not getattr(self, "ran_code", None) or not hasattr(self.app, "plan_syntax_fix"):
            return False
        plan, why_not = self.app.plan_syntax_fix(self.ran_code)
        if plan is None:
            if why_not:
                self._add(f"\nℹ {why_not}\n", "note")
            return False
        fix = plan["fix"]
        if not messagebox.askyesno(
            "Fix the syntax error?",
            f"Line {plan['line_in_node']} of '{plan['name']}' has {fix.why}:\n\n"
            f"  - {fix.old.strip()}\n  + {fix.new.strip()}\n\n"
            + ("That should make the program compile. " if fix.clean else "That moves past this error (another one remains). ")
            + "Fix it and run again?\n(One Undo step.)",
            parent=self.win,
        ):
            return False
        if not self.app.apply_syntax_fix(plan):
            self._add("\nℹ The fix could not be put into the blocks cleanly, so nothing was changed.\n", "note")
            return False
        self.begin(retry=True)
        return True

    # ---- the project's requirement list ---------------------------------------------------
    def check_requirements(self):
        """Before a run: install what the project's list needs and Python lacks (asking first, by default).
        True when that is under way (begin() is called again when it ends)."""
        try:
            specs = self.app.project_requirements()
        except AttributeError:
            return False
        mode = self.app.settings.get("auto_install_deps", "ask")
        base = program_runner.find_python(self.python_command)
        if not specs or base is None or mode == "never":
            return False
        self._clear()
        self.tried = []
        self._add("Checking the project's requirements…\n", "note")
        self._state(False, "Checking packages…")
        self.again_btn.config(state=tk.DISABLED)
        result = []
        import threading

        threading.Thread(target=lambda: result.append(dep_install.missing(base, env_folder(), specs)), daemon=True).start()
        self._install = (result, "requirements-check")
        self.win.after(100, self._requirements_tick, base, mode)
        return True

    def _requirements_tick(self, base, mode):
        if not self.win.winfo_exists() or self._install is None:
            return
        result, kind = self._install
        if not result:
            self.win.after(100, self._requirements_tick, base, mode)
            return
        self._install = None
        if kind == "requirements-check":
            todo = result[0]
            if not todo:
                self.begin(skip_reqs=True)
                return
            if mode != "always" and not messagebox.askyesno(
                "Install the project's packages?",
                "This project needs: " + ", ".join(todo) + "\n\nInstall them now into Blockliner's own "
                "environment (your system Python is left alone), then run?",
                parent=self.win,
            ):
                self.begin(skip_reqs=True)
                return
            self._add("⬇ Installing " + ", ".join(todo) + "…\n", "note")
            self._state(False, "Installing packages…")
            out = []
            import threading

            threading.Thread(target=lambda: out.append(dep_install.ensure_all(base, env_folder(), todo)), daemon=True).start()
            self._install = (out, "requirements-install")
            self.win.after(150, self._requirements_tick, base, mode)
            return
        for spec, ok, message in result[0]:
            self._add(("✓ " if ok else "❌ ") + message + "\n", "note" if ok else "err")
        self.begin(skip_reqs=True)

    # ---- missing packages ----------------------------------------------------------------
    def offer_install(self):
        """The program died on `No module named 'x'`: install x (asking first, by default) and run again."""
        module = dep_install.missing_module(self.err_text)
        if not module or module in self.tried or len(self.tried) >= MAX_INSTALLS:
            return False
        package, why = dep_install.package_for(module)
        if package is None:
            self._add(f"\nℹ {why}\n", "note")
            return False
        mode = self.app.settings.get("auto_install_deps", "ask")
        if mode == "never":
            self._add(
                f"\nℹ The package '{package}' is missing. Install it with  pip install {package}  "
                "(or let Blockliner do it: Settings > Running code).\n",
                "note",
            )
            return False
        if mode != "always" and not messagebox.askyesno(
            "Install a package?",
            f"The program needs '{package}', which isn't installed.\n\nInstall it now into Blockliner's own "
            "environment (your system Python is left alone), then run again?",
            parent=self.win,
        ):
            self.tried.append(module)
            return False
        self.tried.append(module)
        self._add(f"\n⬇ Installing {package}…\n", "note")
        self._state(False, f"Installing {package}…")
        self.again_btn.config(state=tk.DISABLED)
        result = []
        base = program_runner.find_python(self.python_command)

        def work():
            if base is None:
                result.append((False, None, "Python was not found."))
            else:
                result.append(dep_install.install(base, env_folder(), package))

        import threading

        threading.Thread(target=work, daemon=True).start()
        self._install = (result, package)
        self.win.after(150, self._install_tick)
        return True

    def _install_tick(self):
        if not self.win.winfo_exists() or self._install is None:
            return
        result, package = self._install
        if not result:
            self.win.after(150, self._install_tick)
            return
        self._install = None
        ok, _where, message = result[0]
        self._add(("✓ " if ok else "❌ ") + message + "\n", "note" if ok else "err")
        if ok:
            try:
                if self.app.add_project_requirement(package):
                    self._add(f"  ({package} was added to the project's requirements.)\n", "note")
            except AttributeError:
                pass
            self.begin(retry=True)
        else:
            self._state(False, "Install failed")

    def _state(self, running, label):
        self.status_text = label
        self.status.config(text=label)
        self.stop_btn.config(state=tk.NORMAL if running else tk.DISABLED)
        self.again_btn.config(state=tk.DISABLED if running else tk.NORMAL)
        self.send_btn.config(state=tk.NORMAL if running else tk.DISABLED)
        self.entry.config(state=tk.NORMAL if running else tk.DISABLED)

    def _clear(self):
        self.text.config(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        self.text.config(state=tk.DISABLED)

    def _add(self, chunk, tag=""):
        at_end = self.text.yview()[1] >= 0.999
        self.text.config(state=tk.NORMAL)
        self.text.insert(tk.END, chunk, tag or ())
        extra = int(self.text.count("1.0", tk.END, "chars")[0]) - KEEP_CHARS
        if extra > 0:
            self.text.delete("1.0", f"1.0 + {extra} chars")
        self.text.config(state=tk.DISABLED)
        if at_end:
            self.text.see(tk.END)

    def contents(self):
        return self.text.get("1.0", tk.END)

    def copy(self):
        """The selected part of the output, or all of it, onto the clipboard."""
        ranges = self.text.tag_ranges("sel")
        text = self.text.get(*ranges[:2]) if ranges else self.text.get("1.0", "end-1c")
        self.win.clipboard_clear()
        self.win.clipboard_append(text)
        self.copy_btn.config(text="✓ Copied")
        self.win.after(1200, lambda: self.copy_btn.winfo_exists() and self.copy_btn.config(text="⧉ Copy"))


class RunWindowMixin:
    def run_code(self):
        """Run the generated Python in its own process, in a window with Stop."""
        code = self.get_clean_code()
        if not code or code.startswith("# No code"):
            messagebox.showwarning("No Code", "Generate some code first!")
            return None
        if self.lang_var.get() != "python":
            messagebox.showinfo(
                "Python Only",
                "Blockliner can only run Python code directly.\n\nFor other languages:\n"
                "• Use '\U0001f5a5️ Run in Terminal'\n• Or '\U0001f4dd Open in VS Code'",
            )
            return None

        def fresh():
            code_now = self.get_clean_code()
            return code_now if code_now and not code_now.startswith("# No code") else ""

        folder = None
        try:
            path = self.workspaces[self.active_ws_index].get("filepath")
            folder = os.path.dirname(path) if path else None
        except (AttributeError, IndexError, KeyError, TypeError):
            folder = None
        view = RunView(self, fresh, self.settings.get("python_command", "python3"), cwd=folder)
        self.__dict__.setdefault("_run_views", []).append(view)
        return view

    def project_run_files(self):
        """({path: code}, entry) of the open project's Python files, from the current blocks."""
        import portable
        import project_files

        self.sync_active_tab_state()
        infos = []
        for tab in self.tabs:
            code = ""
            if tab.get("language") == "python":
                with self._language_scope("python"):
                    code = portable.strip_portable(self.generate_code_for_tab(tab, "python")).strip()
            infos.append({"title": tab.get("title"), "followed": tab.get("followed"), "language": tab.get("language"), "code": code})
        files, entry, _notes, chosen = project_files.plan_with_tabs(infos, self.active_tab_index)
        self._last_run_tabs = {name: self.tabs[i] for name, i in chosen.items()}  # for pointing at errors (ui_errorpoint)
        return files, entry

    def run_project(self):
        """Run > Run Whole Project: every Python file of the project side by side, the open one starts."""
        files, entry = self.project_run_files()
        if not files:
            messagebox.showwarning("No Code", "No Python file in this project has code yet.")
            return None
        view = RunView(self, None, self.settings.get("python_command", "python3"), cwd=None, get_project=self.project_run_files)
        self.__dict__.setdefault("_run_views", []).append(view)
        return view
