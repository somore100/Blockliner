# Blockliner: tests/test_node_hash.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Per-node code hash in the metadata: written, ignored for harmless whitespace, and reported when code changed outside (pure)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import portable as P
from nodes_model import make_node

fails = []


def check(label, ok):
    print(f"[{'OK' if ok else 'FAIL'}] {label}")
    if not ok:
        fails.append(label)


h = P.code_hash
check("same code, same hash", h("x = 1\n") == h("x = 1\n"))
check("blank edges, trailing spaces and CRLF don't count", h("x = 1\n") == h("\n\nx = 1   \r\n\n"))
check("a real change differs", h("x = 1\n") != h("x = 2\n"))
check("indentation counts", h("if a:\n    b\n") != h("if a:\nb\n"))

a, b = make_node("first", node_id="a1", order=1), make_node("second", node_id="b2", order=2)
bodies = {"a1": "x = 1\n", "b2": "print(x)\n"}
hashes = {k: h(v) for k, v in bodies.items()}
meta = P.build_metadata([a, b], "python", "a1", hashes)
check("metadata stores the hash", meta["nodes"]["a1"]["hash"] == hashes["a1"])
check("no hashes given, none stored", "hash" not in P.build_metadata([a, b], "python", "a1")["nodes"]["a1"])


def text_for(bodies):
    chunks = []
    for n in (a, b):
        s, e = P.node_marker_lines(n["id"], "#")
        chunks.append((s, bodies[n["id"]], e, ""))
    return P.assemble("", chunks, "", P.render_meta_block(meta, "#"))


top, _, diag = P.rebuild_nodes(text_for(bodies), "python")
check("unchanged file: no notes", diag == [])
top, _, diag = P.rebuild_nodes(text_for({"a1": "x = 1   \n\n", "b2": "print(x)\n"}), "python")
check("whitespace-only change: no notes", diag == [])
top, _, diag = P.rebuild_nodes(text_for({"a1": "x = 5\n", "b2": "print(x)\n"}), "python")
check("edited node is named in the notes, the other is not", len(diag) == 1 and "'a1'" in diag[0] and "edited outside" in diag[0])
check("the file's code wins", top[0]["code"] == "x = 5\n" and top[0]["name"] == "first")
old = {k: dict(v) for k, v in meta["nodes"].items()}
for v in meta["nodes"].values():
    v.pop("hash")
top, _, diag = P.rebuild_nodes(text_for({"a1": "x = 5\n", "b2": "print(x)\n"}), "python")
check("older metadata without hashes: no notes", diag == [])
sys.exit(1 if fails else 0)
