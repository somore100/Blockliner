# Blockliner: tests/test_run_install.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Scripted UI test (run under Xvfb): a run that dies on a missing package offers to install it, installs it (faked here),
and runs again; the three settings behave; things pip can't supply are only explained."""

import os, sys, time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dep_install, ui_runwindow
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def wait(app, cond, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        app.update_idletasks()
        app.update()
        if cond():
            return True
        time.sleep(0.05)
    return False


def main():
    asked, installs = [], []
    messagebox.showinfo = lambda *a, **k: None
    messagebox.showwarning = lambda *a, **k: None
    messagebox.askyesno = lambda *a, **k: (asked.append(a), True)[1]
    ui_runwindow.env_folder = lambda: os.path.join(os.environ.get("TMPDIR", "/tmp"), "blockliner_no_env_here")
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["python_command"] = os.environ.get("BLOCKLINER_TEST_PYTHON") or sys.executable

    def fake_install(base, env, package, run=None):
        installs.append(package)
        return True, "env", f"Installed {package} into Blockliner's environment."

    dep_install.install = fake_install

    def run(code, mode):
        app.settings["auto_install_deps"] = mode
        del asked[:], installs[:]
        app.set_project_requirements([])  # (an install adds to the project's list; each case starts without one)
        v = ui_runwindow.RunView(app, lambda: code, app.settings["python_command"])
        wait(
            app,
            lambda: (
                v.run is None
                and v._install is None
                and v.status_text not in ("", "Running…")
                and not v.status_text.startswith("Installing")
            ),
        )
        return v

    try:
        v = run("import blockliner_missing_pkg\nprint('hi')\n", "ask")
        check("it asks, then installs the package", len(asked) == 1 and installs == ["blockliner_missing_pkg"])
        out = v.contents()
        check(
            "and runs again (the fake changed nothing, so it fails again but is not asked twice)",
            out.count("running again") == 1 and len(asked) == 1,
        )
        check(
            "the package joins the project's requirements",
            app.project_requirements() == ["blockliner_missing_pkg"] and "added to the project's requirements" in out,
        )
        v.close()

        v = run("import blockliner_missing_pkg\n", "always")
        check("'always' installs without asking", not asked and installs == ["blockliner_missing_pkg"])
        v.close()

        v = run("import blockliner_missing_pkg\n", "never")
        check(
            "'never' installs nothing and says what to do",
            not asked and not installs and "pip install blockliner_missing_pkg" in v.contents(),
        )
        v.close()

        v = run("import sqlite3\nraise ModuleNotFoundError(\"No module named 'os'\")\n", "ask")
        check("a standard module is only explained, never installed", not asked and not installs and "ships with Python" in v.contents())
        v.close()

        v = run("print('fine')\n", "ask")
        check("a program that works is left alone", not asked and not installs and "Finished" in v.contents())
        v.close()
        check("asking first is the default", __import__("ui_common").DEFAULT_SETTINGS["auto_install_deps"] == "ask")
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
