# Blockliner: nodes_model.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Pure node-tree helpers (no Tk): node dicts, lookup, execution order."""

import re


def is_protected(node):
    """True for a node the user can't rename, delete, reorder or move: locked (made by the app) or frozen (by the user)."""
    return bool(node.get("locked") or node.get("frozen"))


def make_node(
    name, node_id=None, blocks=None, category=None, kind="function", child_nodes=None, locked=False, node_type_id=None, order=None
):
    """
    A UI-level node: a named container holding one block list, shaped
    EXACTLY like the block lists ui.py has always worked with - a list
    of (block_id, params_dict) tuples, with a container's children
    living in params["_children"] (never a separate .children
    attribute). This is deliberately NOT engine.model.Node's shape
    (BlockInstance objects with a separate .children list) - that
    class was tested in isolation against engine/renderer.py, which
    the live UI's BlockWidget/render_block_list never actually calls.
    Reconciling the two representations is a later (likely
    persistence-related) task, not this one.

    Phase B1: every tab gets exactly one node (name="main"), so this
    is purely an added layer - nothing about what's on screen changes
    yet. Phase B2 is what lets a file hold more than one.

    Phase B3 adds `kind`: "function" (default, has `blocks`) or
    "class" (has `child_nodes` instead - other nodes, not blocks).
    Phase D adds a third kind, "category": a pure visual folder with
    zero codegen effect (also has `child_nodes`, `blocks` always
    empty) - it's just a canvas organizational grouping, invisible to
    generated code. Class is the opposite of category - a real
    code-generation construct whose children render wrapped in
    `class Foo { ... }`. The two are deliberately kept separate:
    category changes editor organization, class changes generated
    code. For now class exists narrowly to make C#/Java's
    auto-created entry point compile (it can't sit outside a class),
    with room left for real OOP semantics later.

    `locked` marks a node as not user-deletable (auto-created entry
    points/wrapping classes) - there's no delete-node feature yet to
    actually enforce this against, but it's set now so that feature
    can honor it from day one instead of needing every entry-point
    node retrofitted later. `node_type_id` ties a node back to the
    node_types.json entry that caused it to be auto-created, if any
    (e.g. "start"), so ensure_entry_point-style logic can recognize
    one already exists instead of creating a duplicate.
    """
    node = {
        "id": node_id or "main",
        "name": name,
        "category": category,
        "kind": kind,
        "blocks": blocks if blocks is not None else [],
        "child_nodes": child_nodes if child_nodes is not None else [],
        "locked": locked,
        "node_type_id": node_type_id,
        # Phase C1: which other nodes (by id) this node's func_call
        # blocks resolve to - always fully recomputed by
        # recompute_references(), never hand-authored or edited
        # directly. Wires are drawn from this, never the reverse.
        "references": [],
        # Derived like references: [{"id": producer node id, "vars": [names]}]
        # = variables this node reads that an earlier node assigns.
        "data_uses": [],
        # Derived like references: {target node id: "call" | "data"} - how this
        # node uses each node it calls (see wire_kinds.py). Never saved.
        "ref_kinds": {},
        # Derived: {target node id: "if ok" / "else" ...} for calls that only
        # run inside a branch (see branch_labels.py). Never saved.
        "ref_branches": {},
    }
    # Execution order (function-kind nodes only): the position this
    # node's blocks take in the generated file. The key is left OUT
    # unless given - an absent key means "legacy/untouched, fill me in
    # by tree position" (see normalize_orders), while an explicit None
    # means "deliberately unassigned" (shown red, generated last).
    if order is not None:
        node["order"] = order
    return node


def find_node_by_id(nodes, node_id):
    """Search a node list (and any class node's child_nodes, at any
    depth) for a node with the given id."""
    for node in nodes:
        if node["id"] == node_id:
            return node
        if node.get("child_nodes"):
            found = find_node_by_id(node["child_nodes"], node_id)
            if found:
                return found
    return None


def function_nodes_in_tree_order(nodes):
    """Every function-kind node (classes/categories hold no blocks, so
    they have no execution order), depth-first in tree order."""
    out = []
    for node in nodes:
        if node.get("kind", "function") == "function":
            out.append(node)
        if node.get("child_nodes"):
            out.extend(function_nodes_in_tree_order(node["child_nodes"]))
    return out


# Blocks that may sit in a node which only DEFINES a function (it is still a "pure function node").
_DEFINITION_ONLY = ("func_def", "comment", "divider", "import_module")


COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")
DESCRIPTION_MAX = 400


def clean_color(value):
    """A node's own colour as "#rrggbb", or None."""
    return value.lower() if isinstance(value, str) and COLOR_RE.fullmatch(value) else None


def clean_description(value):
    """A node's note, trimmed and cut to a sensible length, or None."""
    text = " ".join(value.split()) if isinstance(value, str) else ""
    return text[:DESCRIPTION_MAX] or None


def readable_on(color):
    """Black or white text, whichever reads better on `color`."""
    c = clean_color(color) or "#444444"
    r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
    return "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "#ffffff"


def variables_set_in(node, limit=6):
    """Names the node's code assigns (anywhere inside it), in order: (shown, how many more)."""
    seen = []

    def walk(blocks):
        for entry in blocks or []:
            try:
                block_id, params = entry
            except (TypeError, ValueError):
                continue
            if not isinstance(params, dict):
                continue
            if block_id == "assign_variable" and isinstance(params.get("variable"), str):
                for name in re.split(r"\s*,\s*", params["variable"].strip().strip("()[]")):
                    if name.isidentifier() and name not in seen:
                        seen.append(name)
            walk(params.get("_children"))

    walk(node.get("blocks"))
    return seen[:limit], max(0, len(seen) - limit)


def is_pure_function_node(node):
    """A node that only defines functions (plus comments, dividers, imports) and one of them is
    named like the node itself. Defining runs nothing, so such a node can safely be written before
    the code that calls it, whatever its run order number says."""
    name = (node.get("name") or "").strip()
    named = False
    for entry in node.get("blocks") or []:
        try:
            block_id, params = entry
        except (TypeError, ValueError):
            return False
        if block_id not in _DEFINITION_ONLY:
            return False
        if block_id == "func_def" and isinstance(params, dict) and str(params.get("name") or "").strip() == name:
            named = True
    return named


def sorted_function_nodes(nodes):
    """Function-kind nodes in the order their code is written: by their order number, ties broken by tree position;
    a node with no order key at all is treated as sitting at its tree position (so untouched legacy data generates
    exactly as before); explicitly unassigned (None) nodes go last - still generated, so no code is ever silently
    dropped. One exception to the numbers, so that a call never runs before its definition: a node that only defines
    a function (is_pure_function_node; not a class's methods) moves up to just before the first code that uses it.
    A function nothing earlier uses stays put, so imported code keeps its own order (imports stay above what needs
    them). A node the user marked `ignored` (right-click > Ignore) stays in the project but is left out."""
    fn = [n for n in function_nodes_in_tree_order(nodes) if not n.get("ignored")]

    def key(pair):
        idx, n = pair
        if "order" not in n:
            return (0, idx + 1, idx)
        if n["order"] is None:
            return (1, 0, idx)
        return (0, n["order"], idx)

    return _definitions_first(nodes, [n for _i, n in sorted(enumerate(fn), key=key)])


def _definitions_first(tree, ordered):
    """`ordered` with every function that some code uses moved above that code (and what it uses itself, with it)."""
    in_class, class_methods = set(), {}

    def walk(level, owner):
        for n in level:
            if owner:
                in_class.add(id(n))
                class_methods.setdefault(owner, []).append(n)
            walk(n.get("child_nodes") or [], str(n.get("name") or "").strip() if n.get("kind") == "class" else owner)

    walk(tree, None)
    movable = {
        str(n.get("name") or "").strip(): n for n in ordered if is_pure_function_node(n) and not n.get("indent") and id(n) not in in_class
    }
    if not movable:
        return ordered
    result = list(ordered)
    for user in ordered:
        if id(user) in in_class or any(user is n for n in movable.values()) or _only_prepares(user):
            continue
        wanted, seen, texts = [], set(), [_code_words(user)]
        while texts:
            for word in texts.pop():
                if word in seen:
                    continue
                seen.add(word)
                if word in movable:
                    wanted.append(movable[word])
                    texts.append(_code_words(movable[word]))
                texts.extend(_code_words(method) for method in class_methods.get(word, ()))
        at = next(i for i, n in enumerate(result) if n is user)
        late = [n for n in result[at + 1 :] if any(n is w for w in wanted)]
        if late:
            result = [n for n in result if not any(n is w for w in late)]
            result[at:at] = late
    return result


def _code_words(node):
    """Every name written in a node's code (block settings, nested blocks and a designer window's handlers)."""
    words = set()

    def read(value):
        if isinstance(value, str):
            words.update(re.findall(r"[^\W\d]\w*", value))
        elif isinstance(value, dict):
            for item in value.values():
                read(item)
        elif isinstance(value, (list, tuple)):
            if len(value) == 2 and isinstance(value[0], str) and isinstance(value[1], dict):  # a block: not its type
                read(value[1])
            else:
                for item in value:
                    read(item)

    read(node.get("blocks"))
    read(node.get("ui"))
    return words


def _only_prepares(node):
    """Imports, comments and a docstring run no function, however they are worded."""
    for entry in node.get("blocks") or []:
        try:
            block_id, params = entry
        except (TypeError, ValueError):
            return False
        if block_id in ("comment", "divider") or block_id.startswith("import"):
            continue
        text = str(next(iter(params.values()), "")).strip() if isinstance(params, dict) and len(params) == 1 else ""
        if not (block_id == "raw_code" and text[:3] in ('"""', "'''") and text.endswith(text[:3]) and len(text) >= 6):
            return False
    return True


def run_after(nodes, node, anchor):
    """Give `node` the run order right after `anchor`, pushing later nodes back by one.
    False when the anchor has no run order (it is not set to run), nothing changed then."""
    normalize_orders(nodes)
    base = anchor.get("order")
    if not isinstance(base, int) or node is anchor:
        return False
    for other in function_nodes_in_tree_order(nodes):
        if other is not node and isinstance(other.get("order"), int) and other["order"] > base:
            other["order"] += 1
    node["order"] = base + 1
    return True


def normalize_orders(nodes):
    """Give every function-kind node that has no order key yet the next
    free number, in tree order (so an untouched file keeps today's
    order, entry point first). Never touches an explicit None
    (unassigned) or an existing number. Returns True if it changed
    anything. Idempotent."""
    fn = function_nodes_in_tree_order(nodes)
    taken = [n["order"] for n in fn if isinstance(n.get("order"), int)]
    nxt = (max(taken) if taken else 0) + 1
    changed = False
    for n in fn:
        if "order" not in n:
            n["order"] = nxt
            nxt += 1
            changed = True
    return changed


def next_order(nodes):
    """The number a newly added function node should get."""
    taken = [n["order"] for n in function_nodes_in_tree_order(nodes) if isinstance(n.get("order"), int)]
    return (max(taken) if taken else 0) + 1


def default_active_node_id(nodes):
    """The node a brand-new tab should open into: the first
    function-kind node, searching into class nodes' child_nodes since
    a class itself has no blocks to edit (e.g. for C#/Java, this finds
    the Main/main method nested inside the auto-created wrapping
    class, not the class itself)."""
    for node in nodes:
        if node.get("kind", "function") == "function":
            return node["id"]
        if node.get("child_nodes"):
            found = default_active_node_id(node["child_nodes"])
            if found:
                return found
    return nodes[0]["id"] if nodes else None


def skipped_names(nodes):
    """Names of every function node marked `skipped` (right-click > Skip)."""
    return {n.get("name") for n in function_nodes_in_tree_order(nodes) if n.get("skipped") and n.get("name")}


def _calls_skipped(value, names):
    """True when a param value is (or holds) a call chip to a skipped node."""
    if isinstance(value, dict):
        if value.get("_nested_block") == "func_call":
            p = value.get("_nested_params")
            if isinstance(p, dict) and str(p.get("name") or "").strip() in names:
                return True
        return any(_calls_skipped(v, names) for v in value.values())
    return False


def strip_skipped_calls(blocks, names, replace=None):
    """A copy of `blocks` without any call to a skipped node: a plain call
    block of that name is dropped (or swapped for replace(entry) when a
    replace function is given), and so is any block whose value holds such
    a call (e.g. "text = gen_pw()"), nested containers included. The input
    is never changed. With no names the list is returned as is."""
    if not names:
        return blocks
    out = []
    for entry in blocks or []:
        try:
            bid, params = entry
        except (TypeError, ValueError):
            out.append(entry)
            continue
        if isinstance(params, dict):
            if (bid == "func_call" and str(params.get("name") or "").strip() in names) or any(
                _calls_skipped(v, names) for k, v in params.items() if k != "_children"
            ):
                if replace is not None:
                    out.append(replace(entry))
                continue
            kids = params.get("_children")
            if isinstance(kids, list):
                params = dict(params)
                params["_children"] = strip_skipped_calls(kids, names, replace)
        out.append((bid, params) if isinstance(entry, tuple) else [bid, params])
    return out
