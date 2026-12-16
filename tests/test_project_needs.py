# Blockliner: tests/test_project_needs.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Project needs: cleaned, saved with the project (never in the code), reported on open, never installed. Run under Xvfb."""

import json, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import project_file
import project_needs as N

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    raw = [
        {"kind": "extension", "id": "someone/sb3-decoder", "hint": "  get it   from the depot "},
        {"kind": "extension", "id": "someone/sb3-decoder"},
        {"kind": "extension", "id": "NoSlash"},
        {"kind": "engine", "id": "blender-cli"},
        {"kind": "plugin", "id": "x/y"},
        "junk",
        {"kind": "extension", "id": "a/b", "hint": 5},
    ]
    clean = N.clean(raw)
    check(
        "bad entries and duplicates are left out",
        [(n["kind"], n["id"]) for n in clean] == [("extension", "someone/sb3-decoder"), ("engine", "blender-cli")],
    )
    check("hints are squeezed to one line", clean[0]["hint"] == "get it from the depot")
    check("the list is bounded", len(N.clean([{"kind": "engine", "id": f"e{i}"} for i in range(200)])) == N.MAX_NEEDS)
    ext, eng = clean
    check("an on extension is met", N.status(ext, {"someone/sb3-decoder"}, {"someone/sb3-decoder"}) == "ok")
    check("an installed but off one is not", N.status(ext, {"someone/sb3-decoder"}, set()) == "off")
    check("a missing one is not", N.status(ext, set(), set()) == "missing")
    check("an engine is never met yet", N.status(eng, {"blender-cli"}, {"blender-cli"}) == "unsupported")
    msg = N.open_message(N.unmet(clean, set(), set()))
    check(
        "the open note names each and says nothing is installed",
        "someone/sb3-decoder" in msg and "blender-cli" in msg and "installs nothing" in msg,
    )
    check("nothing missing, no note", N.open_message([]) == "")
    check("id problems are explained", "author/name" in N.id_problem("extension", "x") and N.id_problem("engine", "blender-cli") == "")

    files = [{"title": "m", "language": "python", "nodes": []}]
    text = project_file.dumps_workspace(files, 0, needs=raw)
    data = json.loads(text)
    check("needs are saved in the project file", data["needs"] == clean)
    check("and read back", project_file.parse_workspace_needs(data) == clean)
    check("no needs, no key", "needs" not in json.loads(project_file.dumps_workspace(files, 0)))
    check("damaged needs read as none", project_file.parse_workspace_needs({"needs": "x"}) == [])


def window():
    try:
        from tkinter import messagebox
        from ui import BlocklinerUI
    except ImportError:
        return
    shown = []
    messagebox.showinfo = lambda *a, **k: shown.append(a) or "ok"
    messagebox.showwarning = messagebox.showerror = lambda *a, **k: "ok"
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.save_app_settings = lambda: None
    try:
        app.update()
        check("a new project needs nothing", app.project_needs() == [] and app.check_project_needs() == [] and not shown)
        win = app.project_needs_dialog()
        app.update()
        win.id_var.set("Bad")
        check("a bad id is refused in the window", win.add() is False and win.status.cget("text"))
        win.id_var.set("someone/sb3-decoder")
        win.hint_var.set("from the depot")
        check("a good one is added", win.add() and app.project_needs()[0]["id"] == "someone/sb3-decoder")
        check("the window shows it as not installed", "not installed" in win.box.get(0))
        win.box.selection_set(0)
        check("Remove takes it out", win.remove() and app.project_needs() == [])
        win.id_var.set("someone/sb3-decoder")
        win.add()
        win.destroy()

        app.get_active_node(app.tabs[0])["blocks"][:] = [("print_output", {"value": "1"})]
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "p.json")
        check("the project saves", app._write_project_file(path, quiet=True))
        saved = json.load(open(path, encoding="utf-8"))
        check("the file carries the need", saved.get("needs", [{}])[0].get("id") == "someone/sb3-decoder")
        check("the generated code does not", "sb3-decoder" not in app.get_clean_code())

        import ui_filepicker as filedialog

        filedialog.askopenfilename = lambda *a, **k: path
        shown.clear()
        app.new_workspace()
        app.update()
        app.load_project()
        app.update()
        check("opening it loads the needs", app.project_needs() and app.project_needs()[0]["id"] == "someone/sb3-decoder")
        notes = [s for s in shown if s and s[0] == "This project needs more"]
        check("and says once what is missing", len(notes) == 1 and "sb3-decoder" in notes[0][1] and "installs nothing" in notes[0][1])
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
