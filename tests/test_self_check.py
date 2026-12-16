# Blockliner: tests/test_self_check.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The self-check: every check runs and none fails in a normal checkout; a broken pack makes it fail with a name.
Scripted UI test (run under Xvfb)."""

import os, shutil, sys, tempfile, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import self_check
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def main():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        ctx = app.self_check_context()
        results = list(self_check.run_all(ctx))
        failed = [(n, d) for n, s, d in results if s == "fail"]
        check(f"no check fails {failed}", not failed)
        check("most checks apply here", sum(1 for _n, s, _d in results if s == "ok") >= 10)
        text = self_check.report(ctx, results)
        check("the report names this build and the result", "Blockliner" in text and "passed" in text)

        broken = tempfile.mkdtemp()
        shutil.copytree(os.path.join(here, "languages"), os.path.join(broken, "languages"))
        with open(os.path.join(broken, "languages", "python", "blocks", "print_output.json"), "w") as f:
            f.write('{"display_name": "Print", "category": "Basic", "template": "print([[value]] [[missing]]\\n", "params": []}')
        bad = self_check.Context(os.path.join(broken, "languages"), ctx.ui_packs_root, ctx.python_command)
        status, detail = self_check.run_one(self_check.check_every_block_writes_code, bad)
        check(f"a block that can't be filled in is reported ({detail[:60]})", status == "fail" and "print_output" in detail)
        gone = self_check.Context(os.path.join(broken, "nope"), ctx.ui_packs_root)
        check(
            "a missing languages folder is a failure, not a crash", self_check.run_one(self_check.check_language_packs, gone)[0] == "fail"
        )
        shutil.rmtree(broken, ignore_errors=True)

        win = app.show_self_check()
        deadline = time.time() + 120
        while time.time() < deadline and (getattr(win, "self_check_running", True) or len(win.self_check_results) < len(self_check.CHECKS)):
            app.update()
            time.sleep(0.05)
        check("the window ran every check", len(win.self_check_results) == len(self_check.CHECKS))
        win.copy_btn.invoke()
        check("Copy puts the report on the clipboard", "passed" in app.clipboard_get())
        win.destroy()
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
