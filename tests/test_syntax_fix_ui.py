# Blockliner: tests/test_syntax_fix_ui.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A run that dies on a plain syntax mistake offers a fix (before/after), applies it as one Undo step and runs again;
frozen nodes and 'No' are respected. Run under Xvfb."""

import os, sys, time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ui_runwindow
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


def set_code(app, node, code):
    with app._language_scope("python"):
        node["blocks"] = app.import_code_to_blocks(code)[0]
    app.project_blocks = node["blocks"]
    app.refresh_workspace()
    app.update_generated_code()
    settle(app)


def main():
    asked = []
    answer = [True]
    messagebox.showinfo = lambda *a, **k: None
    messagebox.showwarning = lambda *a, **k: None
    messagebox.askyesno = lambda *a, **k: (asked.append(a), answer[0])[1]
    ui_runwindow.env_folder = lambda: os.path.join(os.environ.get("TMPDIR", "/tmp"), "blockliner_no_env_here")
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["python_command"] = os.environ.get("BLOCKLINER_TEST_PYTHON") or sys.executable
    app.settings["auto_install_deps"] = "never"
    try:
        settle(app)
        tab = app.tabs[app.active_tab_index]
        node = app.get_active_node(tab)
        set_code(app, node, "x = 1\nif x::\n    print('fixed ok')\n")
        v = app.run_code()
        check("a window opens", v is not None)
        wait(app, lambda: v.run is None and v.status_text.startswith("Finished"), 30)
        out = v.contents()
        check(
            "it asked once, naming the doubled colon and the line",
            len(asked) == 1 and "doubled ':'" in asked[0][1] and "if x:" in asked[0][1],
        )
        check("and ran again, printing the result", "running again" in out and "fixed ok" in out)
        check("the blocks now generate the repaired code", "if x::" not in app.generate_code_for_tab(tab, "python"))
        app.undo_project() if hasattr(app, "undo_project") else None
        settle(app)
        v.close()

        node = app.get_active_node(app.tabs[app.active_tab_index])
        set_code(app, node, "def f(a)\n    return a\nprint(f(2))\n")
        del asked[:]
        answer[0] = False
        v = app.run_code()
        wait(app, lambda: v.run is None and v.status_text not in ("", "Running…"))
        check(
            "answering No changes nothing",
            len(asked) == 1
            and "def f(a)\n" in app.generate_code_for_tab(app.tabs[app.active_tab_index], "python")
            and "running again" not in v.contents(),
        )
        v.close()

        answer[0] = True
        del asked[:]
        node["frozen"] = True
        v = app.run_code()
        wait(app, lambda: v.run is None and v.status_text not in ("", "Running…"))
        check("a frozen node is not offered a fix", not asked and "frozen" in v.contents())
        v.close()
        node["frozen"] = False

        del asked[:]
        set_code(app, node, "print(undefined_name_here)\n")
        v = app.run_code()
        wait(app, lambda: v.run is None and v.status_text not in ("", "Running…"))
        check("an ordinary error gets no offer", not asked)
        v.close()
    finally:
        app.destroy()
    sys.exit(1 if FAILURES else 0)


main()
