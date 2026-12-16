# Blockliner: tests/test_add_language_run.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Add language with a run command: the manifest gets a run recipe the app can use; .ino opens as C++. Run under Xvfb."""

import json, os, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import language_scaffold as LS
import run_recipe

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    r = LS.run_recipe_from("php {file}", ".php")
    check("a command becomes a valid recipe", run_recipe.clean(r) is not None and r["steps"][0]["tools"] == [["php"]])
    check("the file ending names the run file", r["filename"] == "blockliner_script.php")
    check("{file} is added when left out", LS.run_recipe_from("lua")["steps"][0]["argv"] == ["{tool}", "{file}"])
    check("arguments are kept", LS.run_recipe_from("ruby -w {file} --x")["steps"][0]["argv"] == ["{tool}", "-w", "{file}", "--x"])
    check("no command, no recipe", LS.run_recipe_from("  ") is None and LS.run_problem("", "") == "")
    check("an ending without a command is refused", "run command" in LS.run_problem("", ".php"))
    check("a command must start with a program", "program" in LS.run_problem("{file}"))
    check("an unclosed quote is refused", "can't be read" in LS.run_problem('php "x'))
    check("a strange ending is refused", "ending" in LS.run_problem("php", "a/b"))
    plan = run_recipe.plan(r, "<?php echo 1;", "/tmp/w", ".txt", which=lambda n: "/usr/bin/php")
    check(
        "the plan writes blockliner_script.php and runs php on it",
        plan.filename == "blockliner_script.php" and plan.steps[0][0][-1].endswith(".php"),
    )


def window():
    try:
        from ui import BlocklinerUI
        from ui_common import FOLLOW_EXTENSIONS, LANGUAGE_EXTENSIONS
    except ImportError:
        return
    check(".ino is C++, also when following a folder", LANGUAGE_EXTENSIONS.get(".ino") == "cpp" and FOLLOW_EXTENSIONS.get(".ino") == "cpp")
    import export_helpers

    check("C++ files are still written as .cpp", export_helpers.file_ending("cpp", LANGUAGE_EXTENSIONS) == ".cpp")
    from tkinter import messagebox

    shown = []
    for name in ("showinfo", "showwarning", "showerror"):
        setattr(messagebox, name, lambda *a, **k: shown.append(a) or "ok")
    work = tempfile.mkdtemp()
    langs = os.path.join(work, "languages")
    shutil.copytree("languages", langs)
    app = BlocklinerUI(initial_lang="python", languages_path=langs)
    app.save_app_settings = lambda: None
    try:
        app.update()
        dlg = app.add_language_dialog()
        app.update()
        dlg.fields["name"].insert(0, "zzlang")
        dlg.fields["comment"].set("//")
        dlg.fields["run"].set("cat")
        dlg.fields["ending"].set(".zz")
        app.on_language_pick = lambda *a, **k: None  # switching is tested elsewhere
        dlg.create()
        app.update()
        manifest = json.load(open(os.path.join(langs, "zzlang", "manifest.json")))
        check("the dialog writes the comment token", manifest["comment_token"] == "//")
        check(
            "and the run recipe",
            manifest["run"]["steps"][0]["argv"] == ["{tool}", "{file}"] and manifest["run"]["filename"] == "blockliner_script.zz",
        )
        check("the app reads that recipe", app.run_recipe_for("zzlang") is not None)
        dlg = app.add_language_dialog()
        app.update()
        dlg.fields["name"].insert(0, "zzplain")
        dlg.create()
        app.update()
        check(
            "leaving the run command empty makes a pack without one",
            "run" not in json.load(open(os.path.join(langs, "zzplain", "manifest.json"))),
        )
    finally:
        app.destroy()
        shutil.rmtree(work, ignore_errors=True)


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
