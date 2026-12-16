# Blockliner: tests/test_run_requirements.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The project's requirement list: installed before Run (asking first by default), edited in a dialog, grown by installs. Run under Xvfb."""

import os, sys, time
import tkinter as tk
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dep_install, ui_runwindow
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def wait(app, cond, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        settle(app)
        if cond():
            return True
        time.sleep(0.05)
    return False


def main():
    asked, installed_specs = [], []
    messagebox.showinfo = lambda *a, **k: None
    messagebox.showwarning = lambda *a, **k: None
    messagebox.askyesno = lambda *a, **k: (asked.append(a), True)[1]
    ui_runwindow.env_folder = lambda: os.path.join(os.environ.get("TMPDIR", "/tmp"), "blockliner_no_env_here")
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["python_command"] = os.environ.get("BLOCKLINER_TEST_PYTHON") or sys.executable
    have = {"already"}
    dep_install.missing = lambda base, env, specs, run=None: [s for s in specs if s not in have]

    def fake_all(base, env, specs, run=None, progress=None):
        installed_specs.extend(specs)
        have.update(specs)
        return [(s, True, f"Installed {s}.") for s in specs]

    dep_install.ensure_all = fake_all
    dep_install.install = lambda base, env, package, run=None: (installed_specs.append(package), True, "env", f"Installed {package}.")[1:]
    try:
        settle(app)
        node = app.get_active_node(app.tabs[0])
        node["blocks"][:] = [("print_output", {"value": "'ran'"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)

        check("a new project has no requirements", app.project_requirements() == [])
        check(
            "setting them marks the project changed",
            app.set_project_requirements(["already", "somepkg>=1", "--bad"]) and app.tabs[0]["dirty"],
        )
        check("only valid entries are kept", app.project_requirements() == ["already", "somepkg>=1"])
        ws = app.workspaces[app.active_ws_index]
        import project_file

        text = project_file.dumps_workspace(ws["files"], ws["active_index"], ws.get("groups"), ws.get("requirements"))
        check(
            "they are saved with the project",
            project_file.parse_workspace_requirements(__import__("json").loads(text)) == ["already", "somepkg>=1"],
        )

        app.settings["auto_install_deps"] = "ask"
        v = app.run_code()
        check(
            "Run asks once, installs only what was missing, then runs",
            wait(app, lambda: v.status_text == "Finished")
            and len(asked) == 1
            and installed_specs == ["somepkg>=1"]
            and "ran" in v.contents().split(),
        )
        v.close()

        del asked[:], installed_specs[:]
        v = app.run_code()
        check(
            "next run: everything is there, nothing asked",
            wait(app, lambda: v.status_text == "Finished") and not asked and not installed_specs,
        )
        v.close()

        have.discard("somepkg>=1")
        app.settings["auto_install_deps"] = "always"
        v = app.run_code()
        check(
            "'always' installs without asking",
            wait(app, lambda: v.status_text == "Finished") and not asked and installed_specs == ["somepkg>=1"],
        )
        v.close()

        have.discard("somepkg>=1")
        del installed_specs[:]
        app.settings["auto_install_deps"] = "never"
        v = app.run_code()
        check("'never' installs nothing", wait(app, lambda: v.status_text == "Finished") and not installed_specs)
        v.close()

        # the dialog
        app.project_run_files = lambda: ({"main.py": "import requests\nimport helper\nimport os\n", "helper.py": "x = 1\n"}, "main.py")
        win = app.requirements_dialog()
        settle(app)
        check("the dialog lists the current entries", win._box.get("1.0", tk.END).split() == ["already", "somepkg>=1"])
        win._status.master.winfo_children()[0].focus_set()
        buttons = {b["text"]: b for b in win.winfo_children()[-1].winfo_children()}
        buttons["Find in code"].invoke()
        settle(app)
        check(
            "Find in code adds the imported packages (not stdlib, not the project's own files)",
            win._box.get("1.0", tk.END).split() == ["already", "somepkg>=1", "requests"],
        )
        win._box.delete("1.0", tk.END)
        win._box.insert("1.0", "requests\nnumpy>=1.24\nnot a name!!\n")
        win._save()
        settle(app)
        check("Save keeps the valid lines", app.project_requirements() == ["requests", "numpy>=1.24"])

        app.set_project_requirements([])
        check(
            "add_project_requirement adds once",
            app.add_project_requirement("tqdm") and not app.add_project_requirement("tqdm") and app.project_requirements() == ["tqdm"],
        )
    finally:
        app.destroy()
    sys.exit(1 if FAILURES else 0)


main()
