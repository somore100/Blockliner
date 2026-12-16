# Blockliner: tests/test_run_command.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A project's own run command: saved with the project, approval before the first run, Run with Project Command, and the
settings window. Run under Xvfb."""

import json, os, sys, tempfile, time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import project_file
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
    asked = []
    messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: "ok"
    answer = {"yes": True}
    messagebox.askyesno = lambda *a, **k: asked.append(a) or answer["yes"]
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    try:
        settle(app)
        check("no command at first", app.project_run_config() == {})
        spec, why = app.custom_run_spec()
        check("a missing command says so", spec is None and "no run command" in why)

        # persistence round trip
        files = [{"title": "m", "language": "python", "nodes": []}]
        data = project_file.dumps_workspace(files, 0, run_config={"command": "echo hi", "folder": ""})
        check("the command is written into the project file", '"run_config"' in data and "echo hi" in data)
        check("and read back", project_file.parse_workspace_run_config(json.loads(data)) == {"command": "echo hi", "folder": ""})
        check("none is written when there is none", "run_config" not in project_file.dumps_workspace(files, 0))
        check("junk in a file is ignored", project_file.parse_workspace_run_config({"run_config": {"command": 5}}) == {})

        app.get_active_node(app.tabs[0])["blocks"][:] = [("print_output", {"value": "1"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        win = app.run_config_dialog()
        settle(app)
        win.command_var.set("a\nb")
        check("a bad command is refused in the window", win.save() is False and win.status.cget("text") != "")
        win.command_var.set("echo from-project; echo $BLOCKLINER_PROJECT_DIR")
        check("a good one saves", win.save() is True)
        check("it is stored with the project", app.project_run_config()["command"].startswith("echo from-project"))
        check("typing it yourself needs no question later", not asked)

        spec, why = app.custom_run_spec()
        check(
            "an unsaved project runs in a temp folder with its files",
            spec is not None and spec["cwd"] is None and spec["command"] and isinstance(spec["files"], dict),
        )

        view = app.run_custom_command()
        check("Run with Project Command opens an output window", view is not None and "echo from-project" in view.win.title())
        check("it runs and finishes", wait(app, lambda: view.status_text == "Finished"))
        check("its output appears", "from-project" in view.contents())
        view.close()

        # a command that arrived with a file is asked about once
        app.settings["run_command_ok"] = []
        answer["yes"] = False
        check("declining runs nothing", app.run_custom_command() is None and len(asked) == 1)
        answer["yes"] = True
        view = app.run_custom_command()
        check("accepting runs it", view is not None and len(asked) == 2)
        wait(app, lambda: view.status_text == "Finished")
        view.close()
        view = app.run_custom_command()
        check("and is remembered: no second question", view is not None and len(asked) == 2)
        wait(app, lambda: view.status_text == "Finished")
        view.close()

        # a folder that does not exist
        folder = tempfile.mkdtemp()
        app.set_project_run_config({"command": "pwd", "folder": os.path.join(folder, "nope")})
        spec, why = app.custom_run_spec()
        check("a missing folder is reported", spec is None and "does not exist" in why)
        app.set_project_run_config({"command": "pwd", "folder": folder})
        spec, why = app.custom_run_spec()
        check("a named folder is used as it is", spec is not None and spec["cwd"] == os.path.abspath(folder) and spec["files"] is None)

        win = app.run_config_dialog()
        win.remove()
        check("Remove clears it", app.project_run_config() == {})
        view_or_dialog = app.run_custom_command()
        check("Run with no command opens the settings window", view_or_dialog is not None and hasattr(view_or_dialog, "command_var"))
        view_or_dialog.destroy()

        commands = [c[0] for c in app.commands_table()] if hasattr(app, "commands_table") else None
        if commands is not None:
            check("both commands are in the command list", "run.custom" in commands and "run.custom_settings" in commands)
    finally:
        app.destroy()
    sys.exit(1 if FAILURES else 0)


main()
