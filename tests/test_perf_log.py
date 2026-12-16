# Blockliner: tests/test_perf_log.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Timings in the terminal: off by default; on, each step is reported once drawn and a stall prints where the program is.
Scripted UI test (run under Xvfb)."""

import contextlib, io, os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import perf_log
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        check("off by default", not perf_log.on and getattr(app, "_perf_watchdog", None) is None)
        perf_log.on = True
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            perf_log.install(app)
            perf_log.install(app)
            app.refresh_workspace()
            app.update()
        check("a step is timed once, with the view it was in", out.getvalue().count("[timing] refresh_workspace (Blocks view):") == 1)
        dog = app._perf_watchdog
        dog.stop.set()  # drive it by hand
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            dog.check(time.monotonic() + 10)
            dog.check(time.monotonic() + 11)
            dog.beat = time.monotonic() + 1
            dog.check(dog.beat)
        text = out.getvalue()
        check("a stall is reported once, then the recovery", text.count("has not answered") == 1 and "answering again" in text)
        perf_log.on = False
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            app.refresh_workspace()
            app.update()
        check("switched off, nothing is printed", "[timing]" not in out.getvalue())
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
