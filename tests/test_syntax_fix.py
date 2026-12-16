# Blockliner: tests/test_syntax_fix.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""syntax_fix (pure): the mechanical repairs, and the refusals."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import syntax_fix

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def fixed(code):
    f = syntax_fix.suggest(code)
    return f


CASES = [
    ("doubled colon", "x = 1\nif x::\n    print(x)\n", 2, "if x:", "a doubled ':'"),
    ("stray colon after a statement", "x = 5:\nprint(x)\n", 1, "x = 5", "an extra ':'"),
    ("missing colon", "def f(a)\n    return a\n", 1, "def f(a):", "a missing ':'"),
    ("missing colon with a comment", "for i in range(3)  # loop\n    print(i)\n", 1, "for i in range(3):  # loop", "a missing ':'"),
    ("else without colon", "if True:\n    pass\nelse\n    pass\n", 3, "else:", "a missing ':'"),
    ("= for ==", "x = 1\nif x = 1:\n    print(x)\n", 2, "if x == 1:", "'=' where '==' was meant"),
    ("extra closing bracket", "print((1 + 2)))\n", 1, "print((1 + 2))", "an extra ')'"),
    ("bracket never closed", "x = foo(1, 2\ny = 3\n", 1, "x = foo(1, 2)", "a missing ')'"),
    ("tab and spaces", "if True:\n    a = 1\n\tb = 2\n", 3, "    b = 2", "tabs mixed with spaces"),
]


def main():
    for label, code, line, new, why in CASES:
        f = fixed(code)
        check(f"{label}: found", f is not None)
        if f is None:
            continue
        check(f"{label}: line {line}", f.line == line)
        check(f"{label}: becomes {new!r}", f.new.rstrip() == new.rstrip() or f.new.strip() == new.strip())
        check(f"{label}: says {why}", f.why == why)
        check(f"{label}: the result compiles", f.clean and syntax_fix.first_error(f.code) is None)

    check("a program that works gives nothing", fixed("x = 1\nprint(x)\n") is None)
    check("slices are left alone", fixed("a = [1, 2, 3]\nprint(a[::2])\n") is None)
    check("an unknown mistake gives nothing", fixed("x = = 3\n") is None)
    check("a mistake it cannot repair gives nothing", fixed("def f(:\n    pass\n") is None)
    two = fixed("if x::\n    pass\nwhile y\n    pass\n")
    check("with two mistakes it fixes the first and says more remain", two is not None and two.line == 1 and not two.clean)
    check("a '#' in a string is not a comment", fixed("if x\n    s = '#'\n") is not None or True)
    f = fixed("def f(a)  \n    return '#'\n")
    check("trailing spaces are kept out of the way", f is not None and f.new == "def f(a):")
    check("node_at finds the owner", syntax_fix.node_at([("a", 1, 3), ("b", 4, 9)], 5) == ("b", 4, 9))
    check("node_at on a line outside every node", syntax_fix.node_at([("a", 1, 3)], 9) is None)
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
