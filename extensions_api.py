# Blockliner: extensions_api.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What extensions may see of the project (pure, no Tk).

`snapshot(files)` is a plain, JSON-safe COPY of the open workspace: nothing in it
is a live object, so an extension can never change the project through it. Edits
go through project.write (a later step). The UI designer's tree and Blockliner's
derived data (references, wire kinds) are left out: they are rebuilt from the
rest and not part of a stable API.
"""

import copy
import json
import uuid

from nodes_model import find_node_by_id, is_protected, make_node, next_order

API_PROJECT_VERSION = 1
MAX_DEPTH = 40  # blocks inside blocks, as a guard against odd data


def _blocks(items, depth=0):
    out = []
    for item in items or []:
        if not isinstance(item, (list, tuple)) or len(item) < 2 or depth > MAX_DEPTH:
            continue
        block_id, params = item[0], item[1] if isinstance(item[1], dict) else {}
        clean = {k: v for k, v in params.items() if not k.startswith("_")}
        entry = {"block": str(block_id), "params": json.loads(json.dumps(clean, default=str))}
        if params.get("_children"):
            entry["children"] = _blocks(params["_children"], depth + 1)
        out.append(entry)
    return out


def _nodes(nodes, depth=0):
    out = []
    for n in nodes or []:
        if not isinstance(n, dict) or depth > MAX_DEPTH:
            continue
        entry = {
            "id": str(n.get("id", "")),
            "name": str(n.get("name", "")),
            "kind": n.get("kind", "function"),
            "has_ui": isinstance(n.get("ui"), dict),
        }
        if entry["kind"] == "function":
            entry["blocks"] = _blocks(n.get("blocks"))
        if n.get("child_nodes"):
            entry["children"] = _nodes(n["child_nodes"], depth + 1)
        out.append(entry)
    return out


def snapshot(files, active_index=0, available_blocks=None):
    """{"version", "active_file", "available_blocks", "files": [{title, language, imports, active_node, nodes}]}

    `available_blocks` is {language: {block id: {"name", "params": {param: default}}}}: the
    block ids an edit may use, so an extension (or the AI behind it) never has to guess."""
    return {
        "version": API_PROJECT_VERSION,
        "active_file": active_index,
        "available_blocks": available_blocks or {},
        "files": [
            {
                "title": f.get("title"),
                "language": f.get("language", "?"),
                "imports": [i for i in f.get("imports", []) if isinstance(i, str)],
                "active_node": f.get("active_node_id"),
                "nodes": _nodes(f.get("nodes")),
            }
            for f in files
        ],
    }


def fingerprint(snap):
    """A short text that changes when the project does (for the changed event)."""
    return json.dumps(snap, sort_keys=True, default=str)


# ---- project.write ---------------------------------------------------------------
MAX_OPS = 200
MAX_NEW_BLOCKS = 5000
MAX_NAME = 60
MAX_CODE = 100000


class EditError(Exception):
    """An edit request was refused; nothing was changed."""


def _text_params(params, wanted, where):
    """Params of a new block: every value text, only names the block declares,
    missing ones filled with the block's defaults."""
    if not isinstance(params, dict):
        raise EditError(f"{where}: params must be an object")
    out = dict(wanted)
    for key, value in params.items():
        if key not in wanted:
            raise EditError(f"{where}: unknown parameter '{key}'")
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise EditError(f"{where}: parameter '{key}' must be text or a number")
        out[key] = str(value)
    return out


def _new_blocks(entries, language, known, counter, where, depth=0):
    if not isinstance(entries, list) or depth > MAX_DEPTH:
        raise EditError(f"{where}: blocks must be a list")
    out = []
    for i, e in enumerate(entries):
        here = f"{where}[{i}]"
        if not isinstance(e, dict) or not isinstance(e.get("block"), str):
            raise EditError(f"{here}: needs a 'block' name")
        wanted = known.get(language, {}).get(e["block"])
        if wanted is None:
            raise EditError(f"{here}: there is no block '{e['block']}' for {language}")
        params = _text_params(e.get("params") or {}, wanted, here)
        if e.get("children"):
            params["_children"] = _new_blocks(e["children"], language, known, counter, here + ".children", depth + 1)
        counter[0] += 1
        if counter[0] > MAX_NEW_BLOCKS:
            raise EditError(f"too many new blocks (most {MAX_NEW_BLOCKS} at once)")
        out.append((e["block"], params))
    return out


def _file(files, op):
    index = op.get("file", 0)
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(files):
        raise EditError(f"there is no file {index!r}")
    return files[index]


def _function_node(file, op, key="node"):
    node = find_node_by_id(file["nodes"], op.get(key))
    if node is None:
        raise EditError(f"there is no node {op.get(key)!r} in that file")
    return node


def _all_nodes(nodes):
    for n in nodes or []:
        yield n
        yield from _all_nodes(n.get("child_nodes"))


def _walk_blocks(blocks):
    """Every (id, params) at any depth: inside containers and inside chips typed into a slot."""
    for block in blocks or []:
        if not (isinstance(block, (tuple, list)) and len(block) == 2 and isinstance(block[1], dict)):
            continue
        yield block
        params = block[1]
        yield from _walk_blocks(params.get("_children"))
        for value in params.values():
            if isinstance(value, dict) and "_nested_block" in value:
                yield from _walk_blocks([(value["_nested_block"], value.get("_nested_params") or {})])


def _not_protected(node, where):
    """The same rule the UI follows: a locked or frozen node is not changed by anyone."""
    if is_protected(node):
        raise EditError(f"{where}: '{node.get('name')}' is locked or frozen, so it can't be changed")


def _rename_calls(f, node, old, new):
    """Point every call of function `old` in the file (and the node's own def line) at `new`, like the UI's rename."""
    count = 0
    if node.get("kind", "function") != "function":
        return 0
    for other in _all_nodes(f["nodes"]):
        if other.get("kind", "function") != "function":
            continue
        for bid, params in _walk_blocks(other.get("blocks")):
            name = (params.get("name") or "").strip() if isinstance(params.get("name"), str) else None
            if bid == "func_call" and name == old:
                params["name"] = new
                count += 1
            elif bid == "func_def" and other is node and name == old:
                params["name"] = new
                count += 1
    return count


def preview_edits(edits, max_lines=30, per_edit=8):
    """What the edits would put in, as text lines for an approval box: the code of a set_code (its first lines), the block
    and its parameters of an add_block. Never raises on odd input (the edits are checked later by apply_edits)."""
    out = []
    for e in edits if isinstance(edits, list) else []:
        if not isinstance(e, dict):
            continue
        kind = e.get("op")
        if kind == "set_code" and isinstance(e.get("code"), str):
            lines = e["code"].splitlines()
            out.append(f"new code for node {e.get('node')!r}:")
            out += ["    " + ln[:100] for ln in lines[:per_edit]]
            if len(lines) > per_edit:
                out.append(f"    ... {len(lines) - per_edit} more line(s)")
        elif kind == "add_block":
            params = e.get("params") if isinstance(e.get("params"), dict) else {}
            shown = ", ".join(f"{k}={str(v)[:40]!r}" for k, v in list(params.items())[:4])
            out.append(f"new {e.get('block')!r} block in node {e.get('node')!r}" + (f" ({shown})" if shown else ""))
        elif kind == "add_node":
            out.append(f"new {e.get('kind', 'function')} node {str(e.get('name'))[:60]!r}")
        elif kind == "rename_node":
            out.append(f"rename node {e.get('node')!r} to {str(e.get('name'))[:60]!r}")
    if len(out) > max_lines:
        out = out[:max_lines] + [f"... {len(out) - max_lines} more line(s)"]
    return out


def apply_edits(files, edits, known_blocks, code_to_blocks=None, id_factory=None):
    """Apply a list of edit operations to a COPY of `files` (the caller swaps it
    in only when this returns). Returns (new_files, summary lines); raises
    EditError, changing nothing, when anything is wrong.

    Operations (each a dict with "op"):
      add_node     {file, name, kind: "function" | "category", parent?, blocks?}
      add_block    {file, node, block, params?, children?, index?}
      set_code     {file, node, code}      (turns the code into blocks like Paste Code)
      rename_node  {file, node, name}
    `known_blocks` is {language: {block id: {param: default}}}; `code_to_blocks`
    (language, text) -> blocks does the set_code conversion."""
    if not isinstance(edits, list) or not edits:
        raise EditError("there is nothing to do")
    if len(edits) > MAX_OPS:
        raise EditError(f"too many operations (most {MAX_OPS} at once)")
    new_id = id_factory or (lambda: str(uuid.uuid4())[:8])
    work = copy.deepcopy(files)
    summary, counter = [], [0]
    for n, op in enumerate(edits, 1):
        where = f"operation {n}"
        if not isinstance(op, dict):
            raise EditError(f"{where}: must be an object")
        kind = op.get("op")
        if kind == "add_node":
            f = _file(work, op)
            name = str(op.get("name", "")).strip()
            if not name or len(name) > MAX_NAME:
                raise EditError(f"{where}: the node needs a name (1 to {MAX_NAME} characters)")
            node_kind = op.get("kind", "function")
            if node_kind not in ("function", "category"):
                raise EditError(f"{where}: kind must be 'function' or 'category'")
            siblings = f["nodes"]
            if op.get("parent") is not None:
                parent = find_node_by_id(f["nodes"], op["parent"])
                if parent is None or parent.get("kind") not in ("class", "category"):
                    raise EditError(f"{where}: the parent must be a class or category node")
                siblings = parent.setdefault("child_nodes", [])
            blocks = (
                _new_blocks(op.get("blocks") or [], f["language"], known_blocks, counter, f"{where}.blocks")
                if node_kind == "function"
                else None
            )
            if node_kind == "category":
                node = make_node(name, node_id=new_id(), kind="category", child_nodes=[])
            else:
                node = make_node(name, node_id=new_id(), blocks=blocks, order=next_order(f["nodes"]))
            siblings.append(node)
            summary.append(f"Added {node_kind} node '{name}'" + (f" with {len(blocks)} block(s)" if blocks else ""))
        elif kind == "add_block":
            f = _file(work, op)
            node = _function_node(f, op)
            _not_protected(node, where)
            if node.get("kind", "function") != "function":
                raise EditError(f"{where}: blocks can only go into a function node")
            blocks = _new_blocks([op], f["language"], known_blocks, counter, where)
            index = op.get("index")
            target = node.setdefault("blocks", [])
            if index is None:
                target.extend(blocks)
            elif isinstance(index, int) and not isinstance(index, bool) and 0 <= index <= len(target):
                target[index:index] = blocks
            else:
                raise EditError(f"{where}: 'index' must be between 0 and {len(target)}")
            summary.append(f"Added a '{op['block']}' block to '{node['name']}'")
        elif kind == "set_code":
            f = _file(work, op)
            node = _function_node(f, op)
            _not_protected(node, where)
            code = op.get("code")
            if not isinstance(code, str) or len(code) > MAX_CODE:
                raise EditError(f"{where}: 'code' must be text (most {MAX_CODE} characters)")
            if node.get("kind", "function") != "function" or code_to_blocks is None:
                raise EditError(f"{where}: code can't be set on this node")
            blocks = code_to_blocks(f["language"], code)
            node["blocks"] = list(blocks)
            summary.append(f"Replaced the code of '{node['name']}' ({len(blocks)} block(s))")
        elif kind == "rename_node":
            f = _file(work, op)
            node = _function_node(f, op)
            name = str(op.get("name", "")).strip()
            if not name or len(name) > MAX_NAME:
                raise EditError(f"{where}: the node needs a name (1 to {MAX_NAME} characters)")
            _not_protected(node, where)
            if name != node["name"] and any(n is not node and n.get("name") == name for n in _all_nodes(f["nodes"])):
                raise EditError(f"{where}: another node in that file is already called '{name}'")
            fixed = _rename_calls(f, node, node["name"], name) if name != node["name"] else 0
            summary.append(f"Renamed '{node['name']}' to '{name}'" + (f" (and {fixed} call(s) of it)" if fixed else ""))
            node["name"] = name
        else:
            raise EditError(f"{where}: unknown operation {kind!r}")
    return work, summary
