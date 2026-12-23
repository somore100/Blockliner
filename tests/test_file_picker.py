# Blockliner: tests/test_file_picker.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blockliner's file window: listing, filtering, searching subfolders, open / save / folder choices. Run under Xvfb."""

import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import file_browser as F

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


root = tempfile.mkdtemp()
for rel in ("b.py", "a.md", ".secret.py", "src/deep/find_me.py", "node_modules/find_me_too.py", "docs/x.txt"):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write("x")


def pure():
    names = lambda entries: [e["name"] for e in entries]  # noqa: E731
    check("folders first, hidden left out", names(F.list_dir(root)[0]) == ["docs", "node_modules", "src", "a.md", "b.py"])
    check("the file type filters files, not folders", names(F.list_dir(root, ["*.py"])[0]) == ["docs", "node_modules", "src", "b.py"])
    check("hidden on request", ".secret.py" in names(F.list_dir(root, hidden=True)[0]))
    check("folder mode shows folders", names(F.list_dir(root, dirs_only=True)[0]) == ["docs", "node_modules", "src"])
    check("a folder that can't be read says so", F.list_dir(os.path.join(root, "nope"))[1] != "")
    found = [e["name"] for e in F.search(root, "FIND me", ["*.py"]) if e]
    check("search goes below, skips dependency folders", found == [os.path.join("src", "deep", "find_me.py")])
    check("\"*\" and \"*.*\" mean every file", F.patterns_of("*.*") == [] and F.patterns_of("*") == [])
    check(
        "a default ending is added only when there is none",
        F.with_extension("a", ".py") == "a.py" and F.with_extension("a.c", ".py") == "a.c",
    )


def window():
    try:
        import tkinter as tk
        from tkinter import messagebox
        import ui_filepicker as P
    except ImportError:
        return
    app = tk.Tk()
    app.withdraw()
    asked = []
    messagebox.askyesno = lambda *a, **k: asked.append(a) or False
    try:
        types = [("Code", "*.py"), ("All files", "*.*")]
        p = P.FilePicker(app, "open", filetypes=types, initialdir=root)
        app.update()
        rows = lambda: [p.rows[i]["name"] for i in p.tree.get_children()]  # noqa: E731
        check("opens in the given folder with the first type", rows() == ["docs", "node_modules", "src", "b.py"])
        p.type_var.set("All files")
        p.refresh()
        check("another type shows more", "a.md" in rows())
        p.search_var.set("find")
        for _ in range(200):
            app.update()
            if p.job is None:
                break
        check("searching lists matches from below", rows() == [os.path.join("src", "deep", "find_me.py")])
        p.accept()
        check("Open takes the match", p.result == os.path.join(root, "src", "deep", "find_me.py") and not p.win.winfo_exists())

        p = P.FilePicker(app, "folder", initialdir=root)
        p.accept()
        check("Choose this folder", p.result == root)

        p = P.FilePicker(app, "save", initialdir=root, initialfile="new", defaultextension=".json")
        p.accept()
        check("Save adds the ending", p.result == os.path.join(root, "new.json"))
        p = P.FilePicker(app, "save", initialdir=root, initialfile="b.py")
        p.accept()
        check("Save asks before replacing, and No keeps the window", asked and p.result == "" and p.win.winfo_exists())
        p.win.destroy()

        p = P.FilePicker(app, "open_many", filetypes=[("All files", "*.*")], initialdir=root)
        app.update()
        check("choosing several: nothing chosen yet means an empty tuple", p.result == ())
        files = [i for i in p.tree.get_children() if not p.rows[i]["is_dir"]]
        p.tree.selection_set(files)
        p.accept()
        check(
            "several files are chosen at once",
            p.result == (os.path.join(root, "a.md"), os.path.join(root, "b.py")) and not p.win.winfo_exists(),
        )
        p = P.FilePicker(app, "open_many", filetypes=[("All files", "*.*")], initialdir=root)
        app.update()
        folder = [i for i in p.tree.get_children() if p.rows[i]["name"] == "src"][0]
        p.tree.selection_set(folder)
        p.accept()
        app.update()
        check("a folder is entered, not chosen", p.win.winfo_exists() and p.folder == os.path.join(root, "src") and p.result == ())
        p.path_var.set(os.path.join(root, "b.py"))
        p.go_typed()
        check("a typed path is one file, still a tuple", p.result == (os.path.join(root, "b.py"),))
        p = P.FilePicker(app, "open_many", initialdir=root)
        p.win.destroy()
        check("closing it chooses nothing", p.result == ())

        P.configure("system")
        check("the setting can switch to the system's windows", not P.themed())
        P.configure("blockliner")
        check("and back", P.themed())
        app.after(100, lambda: [w.destroy() for w in app.winfo_children() if isinstance(w, tk.Toplevel)])
        check("closing the window chooses nothing", P.askopenfilename(initialdir=root) == "")
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
