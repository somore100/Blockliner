# Blockliner: tests/test_import_files.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Import files: the plan of what each file becomes (pure), and the window that shows it before anything is made:
several files or a folder, the way code is cut, leaving nodes out, renaming, merging, a new tab per file or into the open
file, one Undo step. Scripted UI test (run under Xvfb)."""

import os, sys, tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import import_plan as P
import project_scan
from ui_common import LANGUAGE_EXTENSIONS

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


PY = "import os\nimport sys\n\nclass A(B):\n    def f(self):\n        pass\n\n    def g(self):\n        return 2\n\nprint(1)\n\n@dec\ndef h():\n    return 1\n"
RS = 'use std::io;\n\nstruct P {\n    x: i32,\n}\n\nfn main() {\n    println!("a");\n}\n'
C = "#include <stdio.h>\n\nint main(int argc)\n{\n    return 0;\n}\n"


def entry(rel, lang="python"):
    return {"path": "/x/" + rel, "rel": rel, "language": lang, "ok": True, "reason": "", "size": 1}


def pure():
    fp = P.FilePlan(entry("pkg/a.py"), PY)
    names = lambda plan: [n.name for n in plan.nodes]  # noqa: E731
    check("per definition: the plain runs, the class, the function", names(fp) == ["imports", "A", "top_level", "h"])
    check("a class shows its header and methods under it", [c[0] for c in fp.nodes[1].children] == ["A_header", "f", "g"])
    check("the tab is named after the file", fp.title == "a.py" and fp.stem == "a")
    check("nothing is lost: the nodes put together are the file", "".join(n.code for n in fp.nodes) == PY)
    fp.split("classes")
    check("a class stays whole in the other strategy", names(fp) == ["imports", "A", "top_level", "h"] and not fp.nodes[1].children)
    fp.split("file")
    check("one node per file, named after the file", names(fp) == ["a"] and fp.nodes[0].code == PY)
    check("an empty file has no nodes", P.FilePlan(entry("e.py"), "  \n").nodes == [])

    fp = P.FilePlan(entry("a.py"), PY)
    check("a class split into methods cannot be merged", not fp.can_merge(0) and not fp.can_merge(1) and not fp.can_merge(3))
    check("the last node has no next one", not fp.can_merge(len(fp.nodes) - 1))
    fp.split("classes")
    check("renaming", fp.rename(3, "helper") and fp.nodes[3].name == "helper" and fp.edited)
    check("an empty or unchanged name is ignored", not fp.rename(3, "  ") and not fp.rename(3, "helper"))
    before = "".join(n.code for n in fp.nodes)
    check("merging with the next node", fp.merge_with_next(2) and names(fp) == ["imports", "A", "helper"])
    check("code that ends up holding a definition takes its name", fp.merge_with_next(0) and names(fp) == ["A", "helper"])
    check("merging loses no code", "".join(n.code for n in fp.nodes).replace("\n", "") == before.replace("\n", ""))
    fp.nodes[0].include = False
    check("only ticked nodes are made", [n.name for n in fp.chosen()] == ["helper"])
    fp.include = False
    check("a file left out makes nothing", fp.chosen() == [] and fp.marked_text() == "")
    fp.include = True
    text = fp.marked_text("#")
    check(
        "the marker text holds the chosen nodes only", "helper" in text and "class A" not in text.split("helper")[0].split("start")[-1:][0]
    )
    check("it uses the language's comment token", P.FilePlan(entry("m.rs", "rust"), RS).marked_text("//").startswith("// "))
    plans = [P.FilePlan(entry("a.py"), PY), P.FilePlan(entry("m.rs", "rust"), RS)]
    check("tally counts files, nodes and lines", P.tally(plans)[:2] == (2, 4 + 3))
    check("a file can be left out of the tally", P.tally(plans, lambda p: p.language == "rust")[:2] == (1, 3))

    root = tempfile.mkdtemp()
    path = os.path.join(root, "x.py")
    open(path, "w").write("a=1\n")
    row = project_scan.file_entry(path, "x.py", LANGUAGE_EXTENSIONS)
    check("a single file gets a scan row like a folder's", row["ok"] and row["language"] == "python" and row["rel"] == "x.py")
    check("a missing file is not ok", not project_scan.file_entry(os.path.join(root, "no.py"), "no.py", LANGUAGE_EXTENSIONS)["ok"])
    check("an unknown type is not ok", not project_scan.file_entry(path + ".zz", "x.zz", LANGUAGE_EXTENSIONS)["ok"])


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def window():
    from ui import BlocklinerUI
    import ui_importfiles

    root = tempfile.mkdtemp()
    for rel, data in (("main.py", PY), ("src/lib.rs", RS), ("src/util.c", C), ("empty.py", "\n"), ("notes.zz", "x")):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(data)
    open(os.path.join(root, "bin.py"), "wb").write(b"\0\1\2")

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["zoom_feel"] = "classic"
    app.save_app_settings = lambda: None
    app.geometry("1300x800")
    try:
        settle(app)
        check(
            "File menu has Import Files and Import Folder",
            {"Import Files...", "Import Folder..."} <= {label for _t, es in app.topbar_menu_spec() for label, _c in [e for e in es if e]},
        )
        dlg = app.open_project_dialog(folder=root)
        settle(app)
        tree = dlg.tree
        titles = [p.title for p in dlg.plans]
        check("the folder's importable files are the plans", titles == ["main.py", "lib.rs", "util.c"])
        check(
            "empty and binary files are skipped with a reason",
            sorted(e["rel"] for e in dlg.skipped) == ["bin.py", "empty.py"] and all(e["reason"] for e in dlg.skipped),
        )
        check(
            "a file of no known type is not listed at all",
            not any("notes.zz" in str(tree.item(i, "text")) for i in tree.get_children("skipped")),
        )
        node_rows = [tree.item(i, "text").strip() for i in tree.get_children("f0")]
        check("main.py's nodes are listed under it", node_rows == ["imports", "A", "top_level", "h"])
        check("a class lists its methods", [tree.item(i, "text").strip() for i in tree.get_children("f0n1")] == ["A_header", "f", "g"])
        check(
            "the summary says what will be made",
            "3 file(s), 9 node(s)" in dlg.summary.cget("text") and "9 node(s)" in dlg.create_btn.cget("text"),
        )

        tree.selection_set("f0n1")
        settle(app)
        shown = dlg.preview.get("1.0", "end")
        check("selecting a node shows its code", "class A(B):" in shown and "def g(self)" in shown and dlg.name_var.get() == "A")
        check("the merge button is off for a class split into methods", str(dlg.merge_btn.cget("state")) == "disabled")
        tree.selection_set("f0n1c1")
        settle(app)
        check(
            "a method row is shown but cannot be edited",
            "def f(self)" in dlg.preview.get("1.0", "end") and str(dlg.name_entry.cget("state")) == "disabled",
        )
        tree.selection_set("f0")
        settle(app)
        check("a file row shows the whole file", dlg.preview.get("1.0", "end").strip() == PY.strip() and dlg.name_var.get() == "main.py")

        # leave a node out by clicking its tick box
        tree.selection_set("f0n2")
        x0, y0, _w, h = tree.bbox("f0n2", "#0")
        hit = next(dx for dx in range(0, 120) if tree.identify_element(x0 + dx, y0 + h // 2).endswith("image"))
        dlg.on_click(SimpleNamespace(x=x0 + hit, y=y0 + h // 2))
        settle(app)
        plan = dlg.plans[0]
        check(
            "clicking the tick box leaves the node out",
            plan.nodes[2].include is False and [n.name for n in plan.chosen()] == ["imports", "A", "h"],
        )
        check("and the summary follows", "8 node(s)" in dlg.create_btn.cget("text"))
        dlg.on_click(SimpleNamespace(x=x0 + hit + 80, y=y0 + h // 2))
        check("a click elsewhere on the row only selects it", plan.nodes[2].include is False)
        tree.selection_set("f0n2")
        dlg.toggle_selected()
        check("Space ticks it again", plan.nodes[2].include is True)

        # rename and merge
        tree.selection_set("f0n3")
        dlg.name_var.set("helper")
        dlg.apply_name()
        check("renaming a node", plan.nodes[3].name == "helper" and tree.item("f0n3", "text").strip() == "helper")
        dlg.strategy_var.set(dict(P.STRATEGIES)["classes"])
        dlg.change_strategy()  # the test runner answers Yes to "Split again?"
        settle(app)
        check(
            "cutting the code another way starts over (after asking)",
            plan.strategy == "classes" and plan.nodes[3].name == "h" and not plan.nodes[1].children,
        )
        tree.selection_set("f0n0")
        settle(app)
        check("now nodes can be merged", str(dlg.merge_btn.cget("state")) == "normal")
        dlg.merge()
        settle(app)
        check(
            "merging joins the node with the next one",
            [n.name for n in plan.nodes] == ["A", "top_level", "h"]
            and "import os" in plan.nodes[0].code
            and "class A" in plan.nodes[0].code,
        )
        tree.selection_set("f0")
        dlg.name_var.set("start.py")
        dlg.apply_name()
        check("the tab name can be changed", plan.title == "start.py")

        # leave a file out, then create
        dlg.plans[2].include = False
        dlg.update_state()
        n0 = len(app.tabs)
        files, nodes = dlg.create()
        settle(app)
        check("Create made a tab per file that was left in", files == 2 and nodes == 3 + 3 and len(app.tabs) == n0 + 2)
        check("the window is gone", not dlg.win.winfo_exists())
        check("several new tabs end on the Files layer", app.view_mode == "files")
        tabs = {t["title"]: t for t in app.tabs[n0:]}
        check(
            "tabs are named as in the window, each in its own language",
            sorted(tabs) == ["lib.rs", "start.py"] and tabs["lib.rs"]["language"] == "rust",
        )
        check("the nodes are the chosen ones, with the new name", [n["name"] for n in tabs["start.py"]["nodes"]] == ["A", "top_level", "h"])
        app.switch_to_tab(app.tabs.index(tabs["start.py"]))  # its language pack is the one that generates its code
        settle(app)
        code = app.generate_code_for_tab(tabs["start.py"], "python")
        check("the code is all there", "import os" in code and "class A(B):" in code and "def h():" in code and "print(1)" in code)
        app.undo_project()
        settle(app)
        check("one Undo takes all the new tabs away", len(app.tabs) == n0)

        # into the open file
        app.goto_layer("file")
        settle(app)
        tab = app.tabs[app.active_tab_index]
        before = len(tab["nodes"])
        dlg = app.open_project_dialog(folder=root)
        settle(app)
        dlg.mode.set("file")
        dlg.update_state()
        check(
            "files in other languages are left out when going into the open file",
            "left out" in dlg.summary.cget("text") and "1 file(s)" in dlg.summary.cget("text"),
        )
        files, nodes = dlg.create()
        settle(app)
        tab = app.tabs[app.active_tab_index]
        check("only the python file went into the open file", files == 1 and nodes == 4 and len(app.tabs) == n0)
        added = [n["name"] for n in tab["nodes"]][-4:]
        check("its nodes are added, names made unique", added[-1] == "h" and len(tab["nodes"]) >= before + 3)
        app.undo_project()
        settle(app)
        check("Undo takes them out again", len(app.tabs[app.active_tab_index]["nodes"]) == before)

        # nothing to make
        dlg = app.open_import_files_dialog([])
        settle(app)
        check("an empty window cannot create", str(dlg.create_btn.cget("state")) == "disabled" and dlg.create() == (0, 0))
        dlg.win.destroy()

        # Add files...
        picked = [os.path.join(root, "src", "lib.rs"), os.path.join(root, "main.py"), os.path.join(root, "main.py")]
        ui_importfiles.filedialog.askopenfilenames = lambda *a, **k: tuple(picked)
        dlg = app.open_import_files_dialog([])
        dlg.add_files()
        settle(app)
        check("Add files lists them once each", [p.title for p in dlg.plans] == ["lib.rs", "main.py"])
        picked[:] = [os.path.join(root, "src", "util.c")]
        dlg.add_files()
        check("and adds to what is there", [p.title for p in dlg.plans] == ["lib.rs", "main.py", "util.c"])
        tree = dlg.tree
        tree.selection_set("f1")
        settle(app)
        check("Remove file is on for a file row", str(dlg.remove_btn.cget("state")) == "normal")
        dlg.remove_file()
        check("Remove file takes it out", [p.title for p in dlg.plans] == ["lib.rs", "util.c"])
        ui_importfiles.filedialog.askdirectory = lambda *a, **k: root
        dlg.add_folder()
        settle(app)
        check(
            "Add folder adds what the folder holds, files already there once",
            sorted(p.title for p in dlg.plans) == ["lib.rs", "main.py", "util.c"],
        )
        dlg.win.destroy()

        # from the Import Code window
        from tkinter import Button

        def buttons(w):
            out = []
            for ch in w.winfo_children():
                out += ([ch] if isinstance(ch, Button) else []) + buttons(ch)
            return out

        ui_importfiles.filedialog.askopenfilenames = lambda *a, **k: (os.path.join(root, "main.py"),)
        code_dialog = app.open_code_to_blocks_dialog()
        settle(app)
        several = [b for b in buttons(code_dialog) if "Several files" in b.cget("text")]
        check("the Import Code window has a Several files button", len(several) == 1)
        several[0].invoke()
        settle(app)
        check(
            "it opens the preview and closes itself",
            not code_dialog.winfo_exists() and [p.title for p in app.import_files_dialog.plans] == ["main.py"],
        )
        app.import_files_dialog.win.destroy()
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
