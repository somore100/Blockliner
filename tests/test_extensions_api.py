# Blockliner: tests/test_extensions_api.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What extensions see of the project (pure, no Tk)."""

import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import extensions_api as A

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


files = [
    {
        "title": "main.py",
        "language": "python",
        "imports": ["time", 5],
        "active_node_id": "n1",
        "nodes": [
            {
                "id": "n1",
                "name": "main",
                "kind": "function",
                "references": ["x"],
                "ref_kinds": {"x": "call"},
                "blocks": [
                    ("print", {"value": "'hi'"}),
                    ["if", {"cond": "x", "_children": [("print", {"value": "1"})], "_collapsed": True}],
                ],
            },
            {
                "id": "c1",
                "name": "Tools",
                "kind": "category",
                "child_nodes": [{"id": "n2", "name": "f", "kind": "function", "blocks": [], "ui": {"root": {}}}],
            },
        ],
    }
]
snap = A.snapshot(files, 0, {"python": {"print": {"name": "Print", "params": {"value": "x"}}}})
check(
    "the snapshot lists the block ids an edit may use",
    snap["available_blocks"]["python"]["print"]["params"] == {"value": "x"} and A.snapshot([])["available_blocks"] == {},
)
check("a snapshot is plain JSON", json.loads(json.dumps(snap)) == snap)
f = snap["files"][0]
check(
    "file basics and imports (junk dropped)",
    f["title"] == "main.py" and f["language"] == "python" and f["imports"] == ["time"] and f["active_node"] == "n1",
)
n = f["nodes"][0]
check(
    "blocks become {block, params} with nested children",
    n["blocks"][0] == {"block": "print", "params": {"value": "'hi'"}}
    and n["blocks"][1]["children"] == [{"block": "print", "params": {"value": "1"}}],
)
check(
    "internal keys and derived data are left out",
    "_collapsed" not in n["blocks"][1]["params"] and "references" not in n and "ref_kinds" not in n,
)
check(
    "categories hold their nodes; a UI node is flagged",
    f["nodes"][1]["children"][0]["name"] == "f" and f["nodes"][1]["children"][0]["has_ui"] is True and "blocks" not in f["nodes"][1],
)
files[0]["nodes"][0]["blocks"][0][1]["value"] = "changed"
check("it is a copy: changing the project later doesn't change it", snap["files"][0]["nodes"][0]["blocks"][0]["params"]["value"] == "'hi'")
check("the fingerprint changes with the project", A.fingerprint(A.snapshot(files)) != A.fingerprint(snap))
check("damaged data doesn't raise", A.snapshot([{"nodes": [None, 5, {"blocks": ["x", [1]]}]}])["files"][0]["nodes"][0]["blocks"] == [])
known = {"python": {"print": {"value": '"Hello"'}, "if_statement": {"condition": "True"}, "raw_code": {"code": ""}}}
base = [
    {
        "title": "m",
        "language": "python",
        "nodes": [
            {"id": "n1", "name": "main", "kind": "function", "blocks": [("print", {"value": "1"})]},
            {"id": "c1", "name": "Cat", "kind": "category", "child_nodes": []},
        ],
    }
]
ids = iter(["a1", "a2", "a3"])
nf, summary = A.apply_edits(
    base,
    [
        {"op": "add_node", "name": "helper", "blocks": [{"block": "print", "params": {"value": "'x'"}}]},
        {"op": "add_node", "name": "Group", "kind": "category"},
        {"op": "add_node", "name": "inner", "parent": "c1"},
        {
            "op": "add_block",
            "node": "n1",
            "block": "if_statement",
            "params": {"condition": "x"},
            "children": [{"block": "print"}],
            "index": 0,
        },
        {"op": "rename_node", "node": "n1", "name": "start"},
    ],
    known,
    id_factory=lambda: next(ids),
)
check("edits are applied to a copy", base[0]["nodes"][0]["name"] == "main" and len(base[0]["nodes"]) == 2)
names = [n["name"] for n in nf[0]["nodes"]]
check(
    "nodes are added and renamed", names == ["start", "Cat", "helper", "Group"] and nf[0]["nodes"][1]["child_nodes"][0]["name"] == "inner"
)
blocks = nf[0]["nodes"][0]["blocks"]
check(
    "blocks are inserted with defaults filled and children kept",
    blocks[0][0] == "if_statement"
    and blocks[0][1]["condition"] == "x"
    and blocks[0][1]["_children"] == [("print", {"value": '"Hello"'})]
    and blocks[1] == ("print", {"value": "1"}),
)
check("new function nodes get an order", isinstance(nf[0]["nodes"][2]["order"], int))
check(
    "the summary says what happened",
    len(summary) == 5 and summary[0].startswith("Added function node 'helper'") and "Renamed 'main' to 'start'" in summary,
)


def refused(edits, **kw):
    try:
        A.apply_edits(base, edits, known, **kw)
        return None
    except A.EditError as e:
        return str(e)


check("an unknown block is refused", "no block 'nope'" in (refused([{"op": "add_block", "node": "n1", "block": "nope"}]) or ""))
check(
    "an unknown parameter is refused",
    "unknown parameter" in (refused([{"op": "add_block", "node": "n1", "block": "print", "params": {"x": "1"}}]) or ""),
)
check(
    "one bad operation changes nothing at all",
    refused([{"op": "rename_node", "node": "n1", "name": "ok"}, {"op": "bogus"}]) is not None and base[0]["nodes"][0]["name"] == "main",
)
check(
    "bad file, node, parent and index are refused",
    all(
        refused(e)
        for e in (
            [{"op": "rename_node", "file": 5, "node": "n1", "name": "x"}],
            [{"op": "rename_node", "node": "zz", "name": "x"}],
            [{"op": "add_node", "name": "x", "parent": "n1"}],
            [{"op": "add_block", "node": "n1", "block": "print", "index": 99}],
            [{"op": "add_node", "name": ""}],
            [],
        )
    ),
)
check("blocks can't go into a category", refused([{"op": "add_block", "node": "c1", "block": "print"}]) is not None)
check("limits are enforced", refused([{"op": "add_node", "name": "x"}] * (A.MAX_OPS + 1)) is not None)
nf2, s2 = A.apply_edits(
    base,
    [{"op": "set_code", "node": "n1", "code": "a = 1\nb = 2"}],
    known,
    code_to_blocks=lambda lang, text: [("raw_code", {"code": ln}) for ln in text.split("\n")],
)
check("set_code uses the code-to-blocks conversion", len(nf2[0]["nodes"][0]["blocks"]) == 2 and "Replaced the code" in s2[0])
check("set_code without a converter is refused", refused([{"op": "set_code", "node": "n1", "code": "x"}]) is not None)
# the UI's rules apply to the API too: frozen/locked nodes, duplicate names, call sites
rules = [
    {
        "title": "m",
        "language": "python",
        "nodes": [
            {
                "id": "n1",
                "name": "main",
                "kind": "function",
                "blocks": [
                    ("func_call", {"name": "helper"}),
                    ("if_statement", {"condition": "x", "_children": [("func_call", {"name": "helper"})]}),
                ],
            },
            {"id": "n2", "name": "helper", "kind": "function", "blocks": [("func_def", {"name": "helper"}), ("print", {"value": "1"})]},
            {"id": "n3", "name": "kept", "kind": "function", "frozen": True, "blocks": [("print", {"value": "1"})]},
            {"id": "n4", "name": "entry", "kind": "function", "locked": True, "blocks": []},
        ],
    }
]


def refused2(edits):
    try:
        A.apply_edits(rules, edits, known, code_to_blocks=lambda l, x: [])
        return None
    except A.EditError as e:
        return str(e)


check("a frozen node's code can't be replaced", "frozen" in (refused2([{"op": "set_code", "node": "n3", "code": "x = 1"}]) or ""))
check(
    "a frozen node can't get blocks or a new name",
    all(
        "frozen" in (refused2(e) or "")
        for e in ([{"op": "add_block", "node": "n3", "block": "print"}], [{"op": "rename_node", "node": "n3", "name": "z"}])
    ),
)
check("a locked node can't be changed either", "locked" in (refused2([{"op": "rename_node", "node": "n4", "name": "z"}]) or ""))
check("a duplicate name is refused", "already called" in (refused2([{"op": "rename_node", "node": "n2", "name": "main"}]) or ""))
check("renaming to its own name is fine", refused2([{"op": "rename_node", "node": "n2", "name": "helper"}]) is None)
nf3, s3 = A.apply_edits(rules, [{"op": "rename_node", "node": "n2", "name": "assist"}], known)
calls = [p["name"] for n in nf3[0]["nodes"] for b, p in n["blocks"] if b in ("func_call", "func_def")] + [
    nf3[0]["nodes"][0]["blocks"][1][1]["_children"][0][1]["name"]
]
check("every call and the def line follow the rename", calls == ["assist", "assist", "assist"] and "3 call(s)" in s3[0])
check("the original is untouched", rules[0]["nodes"][1]["name"] == "helper" and rules[0]["nodes"][0]["blocks"][0][1]["name"] == "helper")
pv = A.preview_edits(
    [
        {"op": "set_code", "node": "n1", "code": "\n".join(f"line{i}" for i in range(20))},
        {"op": "add_block", "node": "n1", "block": "print", "params": {"value": "'hi'"}},
        {"op": "rename_node", "node": "n1", "name": "x"},
        "junk",
        {"op": "nope"},
    ]
)
check(
    "the approval preview shows the code, capped",
    "    line0" in pv and "    line7" in pv and "    line8" not in pv and any("12 more line" in l for l in pv),
)
check(
    "and the block, with its parameters, and the rename",
    any("'print'" in l and "value=" in l for l in pv) and any("rename node" in l for l in pv),
)
check("odd input gives an empty preview, not an error", A.preview_edits(None) == [] and A.preview_edits([5, None]) == [])
print("\nFAILURES:" if FAILURES else "\nALL OK", FAILURES or "")
sys.exit(1 if FAILURES else 0)
