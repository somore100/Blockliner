# Blockliner: tests/test_open_project.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Open project: language-independent top-level split + folder scan + import dialog. Headless (Xvfb)."""

import os, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import import_plan, portable, project_scan
from ui_common import LANGUAGE_EXTENSIONS
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def names(text):
    return [n for n, _ in portable.split_top_level(text)]


def lossless(text):
    return "".join(c for _, c in portable.split_top_level(text)) == text


PY = "import os\nimport sys\n\nclass A(B):\n    def f(self):\n        pass\n\n    x = 1\n\nA.go()\nprint(1)\n\n@dec\ndef g():\n    return 1\n\nif __name__ == '__main__':\n    g()\n"
C = "#include <stdio.h>\n#include <x.h>\n\nint main(int argc)\n{\n    return 0;\n}\n\nstatic int add(int a)\n{\n  return a;\n}\n"
RS = "use std::io;\n\n// doc\n#[derive(Debug)]\nstruct P {\n    x: i32,\n}\n\nimpl P {\n    fn new() -> P { P{x:1} }\n}\n\nfn main() {\n    println!(\"a\");\n}\n"
GO = "package main\n\nimport \"fmt\"\n\nfunc (s *S) Run() {\n\tfmt.Println()\n}\n\nfunc main() {\n}\n"
HTML = "<!DOCTYPE html>\n<html>\n  <body>\n  </body>\n</html>\n"


def main():
    # ---- the rule, on several languages
    check("python: top-level code runs are one node, class/def/if are nodes", names(PY) == ["imports", "A", "top_level", "g", "if"])
    check("python: decorator stays with its def", portable.split_top_level(PY)[3][1].startswith("@dec\n"))
    check(
        "python: class body (methods, blank lines) stays in one node",
        "def f(self)" in portable.split_top_level(PY)[1][1] and "x = 1" in portable.split_top_level(PY)[1][1],
    )
    check("C: #includes are one node, Allman functions keep their braces", names(C) == ["imports", "main", "add"])
    check(
        "Rust: use / struct / impl / fn, attributes+doc attach",
        names(RS) == ["imports", "P", "P", "main"] and portable.split_top_level(RS)[1][1].startswith("// doc\n#[derive(Debug)]\n"),
    )
    check("Go: method name from receiver form", names(GO) == ["top_level", "imports", "Run", "main"])
    check("HTML: closing tag stays with the element", names(HTML) == ["top_level", "html"])
    check("C#-style namespace is one node", names("namespace App\n{\n    class A\n    {\n    }\n}\n") == ["App"])
    check(
        "nothing is ever dropped",
        all(lossless(t) for t in (PY, C, RS, GO, HTML, "", "x", "a\nb\n", "\n\n", "    indented only\n", '"""d\nnot head\n"""\nx=1\n')),
    )
    check("empty text -> no chunks", portable.split_top_level("") == [])
    check("plain lines only -> one top_level node", portable.split_top_level("a\nb\nc\n") == [("top_level", "a\nb\nc\n")])
    check("lines inside a triple-quoted string are not headers", names('"""d\nfoo\n    bar\n"""\nx=1\n') == ["top_level"])
    check("leading indented line does not crash", lossless("  x\ny\n"))

    # ---- folder scan
    root = tempfile.mkdtemp()

    def w(rel, data, mode="w"):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode) as f:
            f.write(data)

    w("main.py", PY)
    w("src/lib.rs", RS)
    w("src/util.c", C)
    w("data.bin", "# hi\n")
    w("node_modules/x/index.js", "var a=1;\n")
    w(".git/config", "x")
    w("data.py", b"\0\1\2", "wb")
    w("big.py", "x=1\n" * 300000)
    w("notes.go", GO)
    entries, trunc = project_scan.scan_folder(root, LANGUAGE_EXTENSIONS)
    rels = [e["rel"] for e in entries]
    check("skips node_modules and .git", not [r for r in rels if r.startswith(("node_modules", ".git"))])
    check("sorted relative paths with forward slashes", rels == sorted(rels, key=str.lower) and "src/lib.rs" in rels)
    by = {e["rel"]: e for e in entries}
    check(
        "known types are ok with their language",
        by["main.py"]["ok"] and by["main.py"]["language"] == "python" and by["src/lib.rs"]["language"] == "rust",
    )
    check("unknown type listed but not importable", not by["data.bin"]["ok"] and by["data.bin"]["reason"])
    check("binary file refused", not by["data.py"]["ok"] and "text" in by["data.py"]["reason"])
    check("too-big file refused", not by["big.py"]["ok"] and "big" in by["big.py"]["reason"])
    e2, t2 = project_scan.scan_folder(root, LANGUAGE_EXTENSIONS, max_files=2)
    check("max_files truncates and says so", len(e2) == 2 and t2)
    check("missing folder never raises", project_scan.scan_folder(os.path.join(root, "nope"), LANGUAGE_EXTENSIONS) == ([], False))

    # ---- UI import (the window itself is tested in test_import_files.py)
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.save_app_settings = lambda: None
    app.maybe_notify = lambda *a, **k: None
    app.geometry("1300x800")
    app.update()
    check(
        "File menu has Open Project",
        any(l == "Import Folder..." for t, es in app.topbar_menu_spec() for l, _ in [e for e in es if e]),
    )
    n0 = len(app.tabs)
    dlg = app.open_project_dialog(folder=root)
    app.update()
    ok_rels = [e["rel"] for e in entries if e["ok"]]
    check("the folder's importable files are listed", [p.rel for p in dlg.plans] == ok_rels)
    check(
        "the others are listed as skipped",
        sorted(e["rel"] for e in dlg.skipped) == sorted(e["rel"] for e in entries if not e["ok"] and e["language"]),
    )
    files, nodes = dlg.create()
    app.update()
    app.update()
    check("create makes one file tab per file", files == len(ok_rels) and len(app.tabs) == n0 + files)
    check("ends on the Files layer", app.view_mode == "files")
    tabs = {t["title"]: t for t in app.tabs[n0:]}
    py = tabs["main.py"]
    check("tab named after the file, python", py["language"] == "python")
    top_names = [n["name"] for n in py["nodes"]]
    print("   node names:", top_names)
    check(
        "split into nodes by top-level code (unique names)",
        len(top_names) == 5 and len(set(top_names)) == 5 and top_names[1] == "A" and top_names[3] == "g",
    )
    rs = tabs["lib.rs"]
    check("other language gets its own language pack", rs["language"] == "rust")
    check("rust split by the same rule", [n["name"] for n in rs["nodes"]] == ["imports", "P", "P_2", "main"])
    app.switch_to_tab(app.tabs.index(py))
    code = app.generate_code_for_tab(py, "python")
    check(
        "original code survives the round trip",
        "class A(B):" in code and "def g():" in code and "print(1)" in code and "import sys" in code,
    )
    app.switch_to_tab(app.tabs.index(rs))
    check("rust code survives", "struct P" in app.generate_code_for_tab(rs, "rust"))

    # one node per file = no mapping
    dlg2 = app.open_project_dialog(folder=root)
    app.update()
    dlg2.strategy_var.set(dict(import_plan.STRATEGIES)["file"])
    dlg2.change_strategy()
    check("One node per file: a node per plan", all(len(p.nodes) == 1 for p in dlg2.plans))
    dlg2.win.destroy()

    check("cancelled folder dialog does nothing", app.open_project_dialog(folder="") is None)
    bad = next(e for e in entries if not e["ok"])
    check("an entry that cannot be imported imports nothing", app.import_project_file(bad, True) is None)
    n1 = len(app.tabs)
    check(
        "a file can still be opened at once, without the window",
        app.import_project_file(next(e for e in entries if e["ok"]), True) is not None and len(app.tabs) == n1 + 1,
    )
    app.destroy()
    print("\nFAILURES:", FAILURES if FAILURES else "none")
    sys.exit(1 if FAILURES else 0)


main()
