# Blockliner: tests/test_applog.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""applog (pure): the log file is created, errors carry their traceback, thread crashes are recorded."""

import os, sys, tempfile, threading, time

os.environ["BLOCKLINER_DATA_DIR"] = tempfile.mkdtemp(prefix="bl_log_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import applog

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


applog.setup()
applog.setup()
path = applog.log_file()
check("the log lives in the data folder", path.startswith(os.environ["BLOCKLINER_DATA_DIR"]) and os.path.isdir(os.path.dirname(path)))
try:
    1 / 0
except ZeroDivisionError:
    applog.error("while testing")
applog.warn("careful")
text = open(path, encoding="utf-8").read()
check("an error is logged with its traceback", "while testing" in text and "ZeroDivisionError" in text and "Traceback" in text)
check("a warning is logged", "WARNING careful" in text)
t = threading.Thread(target=lambda: [][1], name="boom")
t.start()
t.join()
time.sleep(0.1)
check(
    "a crashing thread is recorded",
    "thread boom" in open(path, encoding="utf-8").read() and "IndexError" in open(path, encoding="utf-8").read(),
)
check("setup twice adds one handler only", len(__import__("logging").getLogger("blockliner").handlers) == 1)
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
