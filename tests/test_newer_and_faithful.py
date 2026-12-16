# Blockliner: tests/test_newer_and_faithful.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Pure: a project from a newer format is flagged; unfaithful regeneration (a re-indented multi-line string) is detected."""

import json, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import project_file, source_writeback

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


future = {
    "format": "x",
    "type": "codebuilder.workspace",
    "version": 9,
    "files": [{"title": "a", "language": "python", "nodes": [{"id": "n1", "name": "main", "kind": "function", "blocks": []}]}],
}
check("a newer format is recognised", project_file.newer_version(future) == 9 and project_file.newer_version({"version": 3}) is None)
files, active, notes = project_file.parse_workspace_data(future, ["python"])
check("opening says so and says what to do", any("newer Blockliner" in n and "Save As" in n for n in notes))
d = tempfile.mkdtemp()
p = os.path.join(d, "p.json")
json.dump(future, open(p, "w"))
check("the file on disk is seen as newer", project_file.file_newer_version(p) == 9)
json.dump({"version": 3}, open(p, "w"))
check(
    "a current file is not", project_file.file_newer_version(p) is None and project_file.file_newer_version(os.path.join(d, "none")) is None
)

orig = 'def f():\n    return """a\n    b"""\n'
check(
    "a re-indented string is unfaithful",
    source_writeback.unfaithful_nodes("python", [("f", orig)], {"f": 'def f():\n    return """a\n        b"""\n'}) == {"f"},
)
check(
    "a reformatted but equal program is fine",
    source_writeback.unfaithful_nodes("python", [("f", "def f( ):\n    return  1\n")], {"f": "def f():\n    return 1\n"}) == set(),
)
check("comments don't matter", source_writeback.unfaithful_nodes("python", [("f", "x = 1  # hi\n")], {"f": "x = 1\n"}) == set())
check("other languages are not checked", source_writeback.unfaithful_nodes("go", [("f", "a")], {"f": "b"}) == set())
check("unparsable original is skipped", source_writeback.unfaithful_nodes("python", [("f", "def (:\n")], {"f": "x"}) == set())
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
