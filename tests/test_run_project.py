# Blockliner: tests/test_run_project.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Run > Run Whole Project: every Python file of the project runs side by side and the open one starts. Run under Xvfb."""

import os, sys, time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
    shown = []
    messagebox.showinfo = lambda *a, **k: shown.append(a)
    messagebox.showwarning = lambda *a, **k: shown.append(a)
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    app.settings["python_command"] = os.environ.get("BLOCKLINER_TEST_PYTHON") or sys.executable
    try:
        settle(app)
        helper = app.tabs[0]
        helper["title"] = "helper"
        app.get_active_node(helper)["blocks"][:] = (
            [("custom_code", {"code": "GREETING = 'hi from helper'"})]
            if "custom_code" in app.blocks
            else [("assign_variable", {"variable": "GREETING", "value": "'hi from helper'"})]
        )
        app.new_tab()
        settle(app)
        main_tab = app.tabs[app.active_tab_index]
        main_tab["title"] = "main"
        app.get_active_node(main_tab)["blocks"][:] = [
            ("assign_variable", {"variable": "x", "value": "1"}),
            ("print_output", {"value": "x"}),
        ]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)

        files, entry = app.project_run_files()
        check("both tabs are project files", sorted(files) == ["helper.py", "main.py"] and entry == "main.py")
        view = app.run_project()
        check(
            "Run Whole Project opens a window titled for the project",
            view is not None and "project, 2 files, starting main.py" in view.win.title(),
        )
        check("it runs and finishes", wait(app, lambda: view.status_text == "Finished"))
        check("the open file's output appears", "1" in view.contents().split())
        view.close()

        app.switch_to_tab(0)
        settle(app)
        v2 = app.run_project()
        check("the open file starts: switching tabs changes the entry", v2 is not None and "starting helper.py" in v2.win.title())
        wait(app, lambda: v2.status_text == "Finished")
        v2.close()
    finally:
        app.destroy()
    sys.exit(1 if FAILURES else 0)


main()
