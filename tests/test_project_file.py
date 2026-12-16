# Blockliner: tests/test_project_file.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Whole-project JSON Save/Load: full node tree round trip, old formats,
damaged data, opens on the Files layer in a new tab. Run under Xvfb."""

import os, sys, json, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import project_file as PF
import ui_codegen
from ui import BlocklinerUI
from ui_common import PRESET_LANGUAGES
from nodes_model import make_node, function_nodes_in_tree_order, find_node_by_id

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    blk = [("print", {"value": "hi", "_children": [("print", {"value": "x"})]})]
    kid = make_node("method", node_id="m1", blocks=blk, order=3)
    cls = make_node("Game", node_id="c1", kind="class", child_nodes=[kid], locked=True)
    cat = make_node("Tools", node_id="cat1", kind="category", category="blue")
    a = make_node("a", node_id="a", blocks=[("x", {"p": 1})], order=None)
    a["canvas_x"], a["canvas_y"] = 10, 20
    a["order"] = None
    a["references"] = ["m1"]
    nodes = [cat, cls, a]
    text = PF.dumps("python", nodes, "m1")
    lang, got, active, notes = PF.parse_project_data(json.loads(text), PRESET_LANGUAGES)
    check("round trip keeps language/active/no notes", lang == "python" and active == "m1" and notes == [])
    check(
        "kinds + class child + locked survive",
        [n["kind"] for n in got] == ["category", "class", "function"] and got[1]["child_nodes"][0]["id"] == "m1" and got[1]["locked"],
    )
    check(
        "blocks come back as tuples incl. nested children",
        got[1]["child_nodes"][0]["blocks"] == blk
        and isinstance(got[1]["child_nodes"][0]["blocks"][0], tuple)
        and isinstance(got[1]["child_nodes"][0]["blocks"][0][1]["_children"][0], tuple),
    )
    check("order number and explicit None survive", got[1]["child_nodes"][0]["order"] == 3 and got[2]["order"] is None)
    check("position + category survive", got[2]["canvas_x"] == 10 and got[0]["category"] == "blue")
    check("references are not saved (derived)", "references" not in json.loads(text)["nodes"][2] and got[2]["references"] == [])
    # old formats
    for label, old in (("bare list", [["x", {"p": 1}]]), ("language+blocks", {"language": "rust", "blocks": [["x", {"p": 1}]]})):
        lang, n, act, notes = PF.parse_project_data(old, PRESET_LANGUAGES)
        check(
            f"old format {label}: one main node",
            len(n) == 1 and n[0]["id"] == "main" and n[0]["blocks"] == [("x", {"p": 1})] and act == "main" and notes,
        )
    check("old format keeps its language", PF.parse_project_data({"language": "rust", "blocks": []}, PRESET_LANGUAGES)[0] == "rust")
    # damaged
    for label, bad in (("string", "hi"), ("empty dict", {}), ("nodes all junk", {"nodes": [1, "x"]}), ("number", 5)):
        try:
            PF.parse_project_data(bad, PRESET_LANGUAGES)
            ok = False
        except ValueError:
            ok = True
        check(f"rejected cleanly: {label}", ok)
    lang, n, act, notes = PF.parse_project_data(
        {
            "language": "klingon",
            "active_node_id": "nope",
            "nodes": [
                {"id": "a", "name": "a", "blocks": [["x", {}], "junk", [1, 2]]},
                {"id": "a", "name": "dup"},
                {"id": "z", "name": "bad kind", "kind": "weird"},
                {"id": "k", "name": "cls", "kind": "class", "child_nodes": [None, {"id": "kk", "name": "kid"}]},
            ],
        },
        PRESET_LANGUAGES,
        "python",
    )
    ids = [x["id"] for x in n]
    check("unknown language -> fallback + note", lang == "python" and any("klingon" in x for x in notes))
    check("bad blocks dropped, good kept", n[0]["blocks"] == [("x", {})])
    check("duplicate ids made unique", len(set(ids)) == len(ids) == 3)
    check("bad kind skipped, bad child skipped, good child kept", n[2]["child_nodes"][0]["id"] == "kk" and len(n[2]["child_nodes"]) == 1)
    check(
        "unknown active id -> a real function node", find_node_by_id(n, act) is not None and find_node_by_id(n, act)["kind"] == "function"
    )
    check("order filled in for legacy nodes", all("order" in x for x in function_nodes_in_tree_order(n)))


def workspace_pure():
    nodes = [make_node("a", node_id="a")]
    files = [
        {"title": "one", "language": "python", "nodes": nodes, "active_node_id": "a", "canvas_x": 5, "canvas_y": 6},
        {"title": "two", "language": "rust", "nodes": [make_node("b", node_id="b")], "active_node_id": "b"},
    ]
    d = json.loads(PF.dumps_workspace(files, 1))
    got, ai, notes = PF.parse_workspace_data(d, PRESET_LANGUAGES)
    check(
        "workspace round trip: files, titles, languages, active file",
        [f["title"] for f in got] == ["one", "two"] and [f["language"] for f in got] == ["python", "rust"] and ai == 1 and notes == [],
    )
    check("file canvas position survives", got[0].get("canvas_x") == 5 and "canvas_x" not in got[1])
    for bad in (99, -1, "x", True, None):
        d["active_file"] = bad
        check(f"bad active_file {bad!r} -> 0", PF.parse_workspace_data(d, PRESET_LANGUAGES)[1] == 0)
    d["active_file"] = 1
    d["files"].insert(0, {"junk": 1})
    got, ai, notes = PF.parse_workspace_data(d, PRESET_LANGUAGES)
    check("damaged file skipped with a note", len(got) == 2 and any("damaged file" in n for n in notes))
    try:
        PF.parse_workspace_data({"files": [1, 2]}, PRESET_LANGUAGES)
        ok = False
    except ValueError:
        ok = True
    check("no readable files -> ValueError", ok)
    got, ai, notes = PF.parse_workspace_data({"language": "python", "blocks": []}, PRESET_LANGUAGES)
    check("old single-file format -> one file", len(got) == 1 and ai == 0 and got[0]["title"] is None)


def main():
    pure()
    workspace_pure()
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    app.update()
    ui_codegen.messagebox.showinfo = lambda *a, **k: None
    errs = []
    ui_codegen.messagebox.showerror = lambda *a, **k: errs.append(a)
    app.maybe_notify = lambda *a, **k: None
    tab = app.tabs[app.active_tab_index]
    fn = function_nodes_in_tree_order(tab["nodes"])
    bid = app.get_raw_code_block_id("python")
    pn = app.get_raw_code_param_name(bid)
    fn[0]["blocks"] = [(bid, {pn: "one = 1"})]
    app.project_blocks = fn[0]["blocks"]
    second = make_node("second", node_id="s2", blocks=[(bid, {pn: "two = 2"})], order=2)
    tab["nodes"].append(second)
    tab["active_node_id"] = "s2"
    app.project_blocks = second["blocks"]
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "p.json")
    check("save writes", app._write_project_file(path))
    data = json.load(open(path))
    check(
        "file is version 3 with every node of every file",
        data["version"] == 3 and {n["id"] for n in data["files"][0]["nodes"]} >= {"s2", fn[0]["id"]},
    )

    ui_codegen.filedialog.askopenfilename = lambda **k: path
    n_tabs = len(app.workspaces)
    app.load_project()
    t = app.tabs[app.active_tab_index]
    check("dirty tab -> opens in a NEW tab", len(app.workspaces) == n_tabs + 1 and not errs)
    check(
        "loaded tab has all nodes + active node",
        find_node_by_id(t["nodes"], "s2") is not None and t["active_node_id"] == "s2" and len(t["nodes"]) == len(tab["nodes"]),
    )
    check("active node's blocks are the live ones", app.project_blocks is find_node_by_id(t["nodes"], "s2")["blocks"])
    check("opens on the Files layer", app.view_mode == "files")
    ws = app.workspaces[app.active_ws_index]
    check("tab titled after the file, path kept, files clean", ws["title"] == "p" and ws["filepath"] == path and not t["dirty"])

    # old format file loads
    old = os.path.join(tmp, "old.json")
    json.dump({"language": "python", "blocks": [[bid, {pn: "z = 9"}]]}, open(old, "w"))
    ui_codegen.filedialog.askopenfilename = lambda **k: old
    app.load_project()
    t = app.tabs[app.active_tab_index]
    check("old-format file loads as one main node", not errs and len(t["nodes"]) == 1 and t["nodes"][0]["blocks"][0][1][pn] == "z = 9")
    # garbage file -> error popup, no new tab
    bad = os.path.join(tmp, "bad.json")
    open(bad, "w").write("[1, 2")
    ui_codegen.filedialog.askopenfilename = lambda **k: bad
    n = len(app.workspaces)
    app.load_project()
    check("garbage file: error shown, no tab added", len(errs) == 1 and len(app.workspaces) == n)
    # several files in one tab: only that tab's files are saved/loaded
    app.new_workspace()
    ws = app.workspaces[app.active_ws_index]
    app.tabs[0]["title"] = "alpha"
    app.tabs[0]["dirty"] = True
    app.create_file_at((50, 50))
    app.tabs[1]["title"] = "beta"
    other = [w for w in app.workspaces if w is not ws][0]
    check("each tab has its OWN files", len(ws["files"]) == 2 and ws["files"] is not other["files"] and len(other["files"]) != 2)
    multi = os.path.join(tmp, "multi.json")
    check("save multi-file tab", app._write_project_file(multi))
    check("saving marks every file of the tab clean", not any(f["dirty"] for f in ws["files"]))
    d = json.load(open(multi))
    check("saved file holds exactly this tab's files", [f["title"] for f in d["files"]] == ["alpha", "beta"])
    ui_codegen.filedialog.askopenfilename = lambda **k: multi
    nws = len(app.workspaces)
    app.load_project()
    got = app.workspaces[app.active_ws_index]
    check(
        "load: new tab with both files, Files layer",
        len(app.workspaces) == nws + 1 and [f["title"] for f in got["files"]] == ["alpha", "beta"] and app.view_mode == "files",
    )
    check("other tabs untouched by the load", other["files"] is not got["files"] and len(ws["files"]) == 2)
    app.switch_workspace(app.workspaces.index(other))
    check("switching tab switches the files shown", app.tabs is other["files"] and app.view_mode == "files")
    # blank tab is reused; a blank-looking tab with several nodes is not
    ui_codegen.filedialog.askopenfilename = lambda **k: path
    app.new_workspace()
    n = len(app.workspaces)
    app.load_project()
    check("blank untouched tab is reused", len(app.workspaces) == n and app.workspaces[app.active_ws_index]["filepath"] == path)
    app.new_workspace()
    app.tabs[app.active_tab_index]["nodes"].append(make_node("empty2", node_id="e2"))
    n = len(app.workspaces)
    app.load_project()
    check("tab with several (empty) nodes is NOT overwritten", len(app.workspaces) == n + 1)
    app.destroy()
    print("FAILURES:", FAILURES)
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
