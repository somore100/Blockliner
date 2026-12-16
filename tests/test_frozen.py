# Blockliner: tests/test_frozen.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A frozen node survives save/reload (project file and portable form) and counts as protected (pure)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import portable as P, project_file, nodes_model
from nodes_model import make_node

fails = []


def check(label, ok):
    print(f"[{'OK' if ok else 'FAIL'}] {label}")
    if not ok:
        fails.append(label)


a = make_node("keep", node_id="a1", order=1)
a["frozen"] = True
b = make_node("free", node_id="b2", order=2)
check("frozen counts as protected, a plain node does not", nodes_model.is_protected(a) and not nodes_model.is_protected(b))
check("locked still counts", nodes_model.is_protected(make_node("m", locked=True)))

data = project_file.build_project_data("python", [a, b], "a1")
check("project file saves frozen", data["nodes"][0].get("frozen") is True and "frozen" not in data["nodes"][1])
back = project_file._node_from_json(data["nodes"][0], set(), [])
check("project file loads frozen", back.get("frozen") is True)
check("a normal node loads unfrozen", not project_file._node_from_json(data["nodes"][1], set(), []).get("frozen"))

meta = P.build_metadata([a, b], "python", "a1")
check("portable metadata keeps frozen", meta["nodes"]["a1"].get("frozen") is True and "frozen" not in meta["nodes"]["b2"])
chunks = []
for n, body in zip([a, b], ["x = 1\n", "y = 2\n"]):
    s, e = P.node_marker_lines(n["id"], "#")
    chunks.append((s, body, e, ""))
text = P.assemble("", chunks, "", P.render_meta_block(meta, "#"))
top, _, _ = P.rebuild_nodes(text, "python")
check("rebuild restores frozen", top[0].get("frozen") is True and not top[1].get("frozen"))
sys.exit(1 if fails else 0)
