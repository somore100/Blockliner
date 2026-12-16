# Blockliner: tests/test_lucode_pack.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The Lucode pack: Lucode code reads into the right blocks and comes back line for line; node names come from `to`.
Runs the result with `lucode` when it is installed. Scripted UI test (run under Xvfb)."""

import os, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from tkinter import messagebox

import portable
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


PROGRAM = """to add_up a b
    give a + b

to hello
    print "hi"

money = 1000
money = money - 250
rule can_buy = money >= 500
when can_buy
    print "can buy"
why can_buy
if money > 900
    print "a lot"
else if money > 100
    print "some"
else
    skip = 0
repeat 3 times
    money = money + 1
n = 1
while n < 10
    n = n * 2
scores = list 90, 75, 82
add 60 to scores
remove item 1 from scores
sort scores
for each score in scores
    print score
first = item 1 of scores
size = count of scores
parts = split "a,b" by ","
line = join parts with " + "
write line to "out.txt"
append "x" to "out.txt"
data = read "out.txt"
# a note
hello
total = add_up 2 3
print total
"""

EXPECTED = {
    "func_def", "func_def_plain", "return_statement", "assign_variable", "change_variable", "rule", "when_block", "why_stmt",
    "if_statement", "elif_statement", "else_statement", "loop_times", "loop_while", "list_create", "list_append",
    "list_remove_at", "list_sort", "loop_for", "item_get", "length_of", "text_split", "text_join", "write_file", "append_file",
    "read_file", "comment", "print_output",
}  # fmt: skip


def walk(blocks):
    for bid, params in blocks:
        yield bid
        yield from walk(params.get("_children", []))


def main():
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="lucode", languages_path="languages")
    try:
        check("Lucode is a language", "lucode" in app.get_available_languages() and app.current_language == "lucode")
        blocks, _matched, raw = app.import_code_to_blocks(PROGRAM)
        used = set(walk(blocks))
        check(f"the lines become their blocks (missing {sorted(EXPECTED - used)})", EXPECTED <= used)
        check(f"at most one line stays raw ({raw})", raw <= 1)
        app.open_text_as_nodes(PROGRAM)
        tab = app.tabs[app.active_tab_index]
        names = [n["name"] for n in tab["nodes"]]
        check(f"commands become nodes by name ({names})", "add_up" in names and "hello" in names)
        code = portable.strip_portable(app.generate_portable_for_tab(tab, "lucode", embed_meta=False))
        squash = lambda text: [line.rstrip() for line in text.splitlines() if line.strip()]
        check("the code comes back line for line", squash(code) == squash(PROGRAM))
        lucode = shutil.which("lucode")
        if lucode:
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "t.luc")
                with open(path, "w") as f:
                    f.write(code)
                run = subprocess.run([lucode, path], cwd=d, capture_output=True, text=True, timeout=30)
                check(
                    f"Lucode runs it ({(run.stderr or run.stdout).strip()[-120:]})", run.returncode == 0 and run.stdout.split()[-1] == "5"
                )
        else:
            print("[skip] lucode is not installed: the program was not run")
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
