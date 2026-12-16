# Blockliner: tests/test_change_plain.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Import changes: whole functions pasted without a === line replace the node of that name; shortened code is refused."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import change_import as C

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def node(name):
    return {"id": name, "name": name, "kind": "function"}


codes = {"greet": '# says hello\ndef greet():\n    print("Hello")\n', "main": "x = 1\n\ndef main():\n    greet()\n"}
nodes = [node("greet"), node("main")]


def plan(text):
    ops, problems = C.parse(text)
    return C.plan(nodes, ops, lambda n: codes[n["name"]]), problems


chat = 'Sure! Around line 50-60, use this:\n```python\nimport os\n\ndef greet():\n    print("Hi")\n\ndef bye():\n    pass\n```\nDone.'
changes, problems = plan(chat)
check("the function replaces its node", changes[0].ok and changes[0].op.kind == "replace" and 'print("Hi")' in changes[0].new)
check("the comment above it is kept", changes[0].new.startswith("# says hello\n"))
check("an unknown one is a new node", changes[1].ok and changes[1].op.kind == "new")
check("loose lines are mentioned", "left out" in problems[0])
changes, _ = plan("def main():\n    pass\n")
check("a node holding more than the function is not overwritten", not changes[0].ok)
changes, _ = plan("def greet():\n    x = 1\n    # ... rest unchanged\n")
check("shortened code is refused", not changes[0].ok and "shortened" in changes[0].error)
changes, _ = plan('=== edit: greet\n<<<<<<< SEARCH\n    print("Hello")\n=======\n    # existing code\n>>>>>>> REPLACE\n')
check("also in an edit", not changes[0].ok)
ops, problems = C.parse("please change line 30")
check("line numbers alone say what to do instead", not ops and "Format" in problems[0])
ops, problems = C.parse(C.EXAMPLE)
check("the example parses", len(ops) == 3 and not problems)

print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
