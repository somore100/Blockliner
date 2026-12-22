# Blockliner: portable.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Portable Blockliner file format (pure, no Tk).

A portable file is ordinary source code plus comment lines that let another
Blockliner rebuild the project:

    # $$$blockliner:node:<id>$$$ start      one pair per function node,
    ...that node's code...                   written in execution order
    # $$$blockliner:node:<id>$$$ end

    # $$$blockliner:meta$$$                 optional, one block at the very
    # { ...JSON, one comment line each... } end of the file
    # $$$blockliner:meta:end$$$

Node markers carry ONLY the node id. Everything else portable (names, kinds,
nesting, canvas positions, ...) lives in the metadata block. The metadata is
optional: without it, nodes are rebuilt as a flat skeleton from the markers.

Only the literal tag text is ever matched, never the surrounding comment
characters, so parsing works whatever comment style a language uses. Nothing
in here raises on bad input - problems become diagnostics strings.
"""

import hashlib
import json
import re

import node_ports
import ui_node
import nodes_model
from nodes_model import function_nodes_in_tree_order

META_VERSION = 1
META_START_TAG = "$$$blockliner:meta$$$"
META_END_TAG = "$$$blockliner:meta:end$$$"

# Node ids in the UI are strings ("main", short uuid hex, ...).
NODE_MARKER_RE = re.compile(r"\$\$\$blockliner:node:([A-Za-z0-9_\-]+)\$\$\$ (start|end)")

# Fallback canvas grid for nodes with no stored position (same spacing the
# Nodes layer uses). Temporary reconstruction heuristic, never authoritative.
GRID_START_X, GRID_START_Y = 30, 20
GRID_COL_WIDTH, GRID_ROW_HEIGHT, GRID_PER_ROW = 260, 150, 3


def grid_position(index):
    row, col = divmod(index, GRID_PER_ROW)
    return GRID_START_X + col * GRID_COL_WIDTH, GRID_START_Y + row * GRID_ROW_HEIGHT


def comment_line(token, text):
    """One comment line; `token` is "#", "//" or an [open, close] pair."""
    if isinstance(token, (list, tuple)) and len(token) == 2:
        return f"{token[0]} {text} {token[1]}"
    return f"{token if isinstance(token, str) else '#'} {text}"


_MARKER_SHAPES = {}


def marker_match(line, token=None):
    """NODE_MARKER_RE's match for a marker line, or None. With the language's comment `token` it must be a whole
    marker line written in that comment, as Blockliner writes it: a Markdown document that shows `# $$$...$$$ start`
    as an example (its comments are <!-- -->) keeps that line as text instead of being cut there. Without a token any
    line holding the tag counts (older callers, and texts whose language is not known)."""
    m = NODE_MARKER_RE.search(line)
    if m is None or not token:
        return m
    key = tuple(token) if isinstance(token, (list, tuple)) else token
    shape = _MARKER_SHAPES.get(key)
    if shape is None:
        opener, closer = (key[0], key[1]) if isinstance(key, tuple) and len(key) == 2 else (key if isinstance(key, str) else "#", "")
        shape = _MARKER_SHAPES[key] = re.compile(
            r"^[ \t]*"
            + re.escape(opener)
            + r"[ \t]*\$\$\$blockliner:node:[A-Za-z0-9_\-]+\$\$\$ (?:start|end)[ \t]*"
            + re.escape(closer)
            + r"[ \t]*\r?\n?$"
        )
    return m if shape.match(line) else None


def node_marker_lines(node_id, token):
    tag = f"$$$blockliner:node:{node_id}$$$"
    return comment_line(token, f"{tag} start"), comment_line(token, f"{tag} end")


# --- metadata --------------------------------------------------------------


def code_hash(code):
    """A short fingerprint of a node's code. Blank edges, trailing spaces and line-end style don't count, so only a
    real change of the code makes it differ."""
    text = "\n".join(line.rstrip() for line in (code or "").replace("\r\n", "\n").strip().split("\n"))
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def build_metadata(nodes, language, active_node_id=None, hashes=None):
    """Portable state for a node tree (list of UI node dicts, with
    child_nodes). Positions that are only loader fallbacks (`_auto_pos`
    still equal to the current position) are left out, so a fallback is
    never promoted to real layout data. `hashes` ({node id: code_hash}) records what each node's code was when this
    was written, so a later read can tell which nodes were edited outside Blockliner."""
    entries = {}
    # A node with no order key sits at its tree position (see
    # nodes_model.sorted_function_nodes), so write that as its order:
    # the file then reopens in exactly the same execution order.
    tree_rank = {id(n): i + 1 for i, n in enumerate(function_nodes_in_tree_order(nodes))}

    def walk(level, parent_id):
        for index, node in enumerate(level):
            entry = {
                "name": node.get("name"),
                "kind": node.get("kind", "function"),
                "parent": parent_id,
                "index": index,
            }
            for key in ("category", "locked", "node_type_id", "ignored", "skipped", "frozen", "indent"):
                if node.get(key):
                    entry[key] = node[key]
            if node.get("port_colors"):
                entry["port_colors"] = node["port_colors"]
            for key in ("color", "description"):
                if node.get(key):
                    entry[key] = node[key]
            if ui_node.is_ui_node(node):
                entry[ui_node.UI_KEY] = node[ui_node.UI_KEY]
                if ui_node.is_detached(node):
                    entry[ui_node.DETACHED_KEY] = True
            if hashes and hashes.get(node["id"]):
                entry["hash"] = hashes[node["id"]]
            if "order" in node:
                entry["order"] = node["order"]
            elif id(node) in tree_rank:
                entry["order"] = tree_rank[id(node)]
            if "canvas_x" in node and "canvas_y" in node:
                pos = (node["canvas_x"], node["canvas_y"])
                if tuple(node.get("_auto_pos") or ()) != pos:
                    entry["x"], entry["y"] = pos
            for key, short in (("canvas_w", "w"), ("canvas_h", "h")):
                if isinstance(node.get(key), (int, float)):
                    entry[short] = node[key]
            entries[str(node["id"])] = entry
            walk(node.get("child_nodes") or [], node["id"])

    walk(nodes, None)
    meta = {"v": META_VERSION, "language": language, "nodes": entries}
    if active_node_id is not None:
        meta["active"] = active_node_id
    return meta


def render_meta_block(meta, token):
    """The metadata block as comment lines. '--' is escaped so the JSON
    can't end an HTML comment early."""
    body = json.dumps(meta, indent=1, sort_keys=True).replace("--", "-\\u002d")
    lines = [comment_line(token, META_START_TAG)]
    lines += [comment_line(token, ln) for ln in body.split("\n")]
    lines.append(comment_line(token, META_END_TAG))
    return "\n".join(lines) + "\n"


def _uncomment(line, opener=None, closer=None):
    """The text of one commented line. opener/closer are what the metadata's start/end
    tag lines used (any language's comment style, e.g. '--' or '<!--' and '-->');
    without them the three usual openers are tried."""
    s = line.strip()
    opener = (opener or "").strip()
    closer = (closer or "").strip()
    if opener:
        if s.startswith(opener):
            s = s[len(opener) :]
    else:
        for known in ("<!--", "//", "#"):
            if s.startswith(known):
                s = s[len(known) :]
                break
    if closer:
        if s.endswith(closer):
            s = s[: -len(closer)]
    elif s.endswith("-->"):
        s = s[:-3]
    return s[1:] if s.startswith(" ") else s


def _meta_span(lines):
    """(start_idx, end_idx) of the metadata block, or None. end_idx is
    None if the block was never closed."""
    start = next((i for i, ln in enumerate(lines) if META_START_TAG in ln), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if META_END_TAG in lines[i]), None)
    return start, end


def protected_line_numbers(lines):
    """1-based numbers of the lines safe mode protects: every node marker line
    and the whole metadata block (start tag to end tag; to the end if it was
    never closed)."""
    out = {i + 1 for i, ln in enumerate(lines) if NODE_MARKER_RE.search(ln)}
    span = _meta_span(lines)
    if span:
        start, end = span
        last = len(lines) - 1 if end is None else end
        out.update(range(start + 1, last + 2))
    return out


# --- building / stripping --------------------------------------------------


def assemble(head, chunks, tail, meta_block=""):
    """head + marker-wrapped chunks + tail (+ blank line + metadata).
    `chunks` is a list of (start_line, code, end_line); marker lines are
    indented to match `code`'s first line."""
    out = [head]
    for start_line, code, end_line, indent in chunks:
        out.append(f"{indent}{start_line}\n{code}{indent}{end_line}\n")
    out.append(tail)
    text = "".join(out)
    if meta_block:
        text += "\n" + meta_block
    return text


def strip_portable(text, token=None):
    """Text-only version: node marker lines and the metadata block removed,
    everything else byte-for-byte. Exact inverse of assemble() (the single
    blank separator before the metadata block goes with it)."""
    lines = text.splitlines(keepends=True)
    span = _meta_span(lines)
    if span:
        start, end = span
        cut_to = len(lines) if end is None else end + 1
        cut_from = start - 1 if start > 0 and lines[start - 1].strip() == "" else start
        lines = lines[:cut_from] + lines[cut_to:]
    return "".join(ln for ln in lines if not marker_match(ln, token))


# --- parsing ---------------------------------------------------------------


def parse_portable(text, ignore_lines=(), token=None):
    """Returns (nodes, meta, diagnostics).
      nodes - [{"id", "code"}] in file order. `code` is the text between a
              node's start/end markers, as written (still indented).
      meta  - the metadata dict, or None if absent/unusable.
      diagnostics - human-readable notes; never fatal.
    Text outside any marker pair is not turned into nodes (it is wrapper
    boilerplate Blockliner regenerates); a note says how much was skipped,
    unless every such line is in `ignore_lines` (the expected wrapper)."""
    ignore_lines = set(ignore_lines)
    diagnostics = []
    lines = text.splitlines(keepends=True)

    meta = None
    span = _meta_span(lines)
    if span:
        start, end = span
        if end is None:
            diagnostics.append("metadata block was never closed - ignored")
        else:
            opener = lines[start].split(META_START_TAG)[0]
            closer = lines[end].split(META_END_TAG, 1)[1] if META_END_TAG in lines[end] else ""
            raw = "\n".join(_uncomment(ln.rstrip("\n"), opener, closer) for ln in lines[start + 1 : end])
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict) and isinstance(parsed.get("nodes"), dict):
                    meta = parsed
                else:
                    diagnostics.append("metadata block has an unexpected shape - ignored")
            except ValueError as exc:
                diagnostics.append(f"metadata block is not valid JSON ({exc}) - ignored")
        cut_to = len(lines) if end is None else end + 1
        lines = lines[:start] + lines[cut_to:]

    nodes, node_lines, open_id, outside_chars = [], [], None, 0
    seen = set()
    all_ids = {m.group(1) for ln in lines for m in [marker_match(ln, token)] if m}

    def close(node_id):
        if node_id in seen:  # a copied marker block: keep it as its own node, not lost
            new_id, n = f"{node_id}_copy", 2
            while new_id in seen or new_id in all_ids:
                new_id, n = f"{node_id}_copy_{n}", n + 1
            seen.add(new_id)
            nodes.append({"id": new_id, "code": "".join(node_lines), "copy_of": node_id})
            diagnostics.append(f"node '{node_id}' appears more than once - the later one was kept as a new node '{new_id}'")
        else:
            seen.add(node_id)
            nodes.append({"id": node_id, "code": "".join(node_lines)})

    for line in lines:
        m = marker_match(line, token)
        if not m:
            if open_id is not None:
                node_lines.append(line)
            elif line.strip() and line.strip() not in ignore_lines:
                outside_chars += len(line)
            continue
        node_id, kind = m.group(1), m.group(2)
        if kind == "start":
            if open_id is not None:
                diagnostics.append(f"node '{node_id}' starts while '{open_id}' is still open - closing '{open_id}' early")
                close(open_id)
                node_lines = []
            open_id = node_id
        else:
            if open_id is None:
                diagnostics.append(f"node '{node_id}' end marker has no start - ignored")
                continue
            if open_id != node_id:
                diagnostics.append(f"node '{open_id}' start closed by '{node_id}' end - trusting the start id")
            close(open_id)
            node_lines, open_id = [], None
    if open_id is not None:
        diagnostics.append(f"node '{open_id}' was never closed - keeping its content")
        close(open_id)

    if outside_chars:
        diagnostics.append(f"{outside_chars} chars outside any node were skipped (wrapper code is regenerated)")
    return nodes, meta, diagnostics


def dedent_code(code, indent):
    """Remove one wrapper indent level (C++/C#/Java bodies) from each line
    that has it; other lines are untouched."""
    if not indent:
        return code
    return "".join(ln[len(indent) :] if ln.startswith(indent) else ln for ln in code.splitlines(keepends=True))


def rebuild_nodes(text, language, wrapper_indent="", wrapper_text="", meta_override=None, token=None):
    """Turn a portable file's text into UI-shaped node descriptions.

    Returns (nodes, active_id, diagnostics). `nodes` is a list of plain
    dicts shaped like make_node's output, except each function node carries
    `code` (its de-indented source) in place of `blocks` - the UI turns that
    into blocks with its Code -> Blocks matcher.

    With metadata: nodes, kinds, nesting, order, state and saved positions
    come from it (markers supply each function node's code). Without it: a
    flat skeleton of function nodes, named after their id, ordered as they
    appear (file order IS execution order). Relationships (wires, parents)
    are never guessed. Nodes without a saved position get a grid slot,
    flagged in `_auto_pos` so it isn't saved back as real layout.
    """
    marked, meta, diagnostics = parse_portable(text, ignore_lines={ln.strip() for ln in wrapper_text.splitlines()}, token=token)
    if meta is None and meta_override is not None:
        meta = meta_override  # sidecar data; a valid block inside the file wins
    code_by_id = {n["id"]: dedent_code(n["code"], wrapper_indent) for n in marked}
    copy_of = {n["id"]: n["copy_of"] for n in marked if n.get("copy_of")}
    file_order = [n["id"] for n in marked]
    active = None

    entries = meta["nodes"] if meta else {}
    if meta:
        if meta.get("language") not in (None, language):
            diagnostics.append(f"metadata says language '{meta.get('language')}', file loaded as '{language}'")
        active = meta.get("active")

    flat = {}

    def new_node(node_id, entry):
        entry = entry if isinstance(entry, dict) else {}
        kind = entry.get("kind", "function")
        node = {
            "id": node_id,
            "name": entry.get("name") or node_id,
            "category": entry.get("category"),
            "kind": kind,
            "blocks": [],
            "child_nodes": [],
            "locked": bool(entry.get("locked", False)),
            "node_type_id": entry.get("node_type_id"),
            "references": [],
        }
        if entry.get("ignored") is True:
            node["ignored"] = True
        if entry.get("skipped") is True:
            node["skipped"] = True
        if entry.get("frozen") is True:
            node["frozen"] = True
        for key, clean in (("color", nodes_model.clean_color), ("description", nodes_model.clean_description)):
            if clean(entry.get(key)):
                node[key] = clean(entry.get(key))
        pc = node_ports.clean_port_colors(entry.get("port_colors"))
        if pc:
            node["port_colors"] = pc
        if kind == "function":
            ui_doc, ui_detached = ui_node.clean_from_json(entry)
            if ui_doc is not None:
                node[ui_node.UI_KEY] = ui_doc
                if ui_detached:
                    node[ui_node.DETACHED_KEY] = True
            node["code"] = code_by_id.get(node_id, "")
            width = entry.get("indent")
            if isinstance(width, int) and not isinstance(width, bool) and 0 < width <= 16:
                node["indent"] = width  # a method: the class indent, added back when code is generated
                node["code"] = dedent_code(node["code"], " " * width)
            if "order" in entry:
                node["order"] = entry["order"]
        if isinstance(entry.get("x"), (int, float)) and isinstance(entry.get("y"), (int, float)):
            node["canvas_x"], node["canvas_y"] = entry["x"], entry["y"]
        for key, short in (("canvas_w", "w"), ("canvas_h", "h")):
            if isinstance(entry.get(short), (int, float)) and not isinstance(entry.get(short), bool):
                node[key] = entry[short]
        return node

    for node_id, entry in entries.items():
        flat[node_id] = new_node(node_id, entry)
        if flat[node_id]["kind"] == "function" and node_id not in code_by_id:
            diagnostics.append(f"node '{node_id}' ({flat[node_id]['name']}) has no markers in the file - restored empty")
        elif (
            flat[node_id]["kind"] == "function"
            and isinstance(entry, dict)
            and isinstance(entry.get("hash"), str)
            and entry["hash"] != code_hash(code_by_id[node_id])
        ):
            diagnostics.append(
                f"node '{node_id}' ({flat[node_id]['name']}) was edited outside Blockliner - its code was taken from the file"
            )

    # markers the metadata doesn't know about: flat extra function nodes
    for node_id in file_order:
        if node_id not in flat:
            if node_id in copy_of:  # a copied block: the original's settings, its own name, no position
                src = entries.get(copy_of[node_id])
                src = src if isinstance(src, dict) else {}
                entry = {k: v for k, v in src.items() if k in ("kind", "category", "parent", "index", "indent", "node_type_id")}
                entry["name"] = f"{src.get('name') or copy_of[node_id]} (copy)"
                flat[node_id] = new_node(node_id, entry)
                entries = dict(entries, **{node_id: entry})
            else:
                if meta:
                    diagnostics.append(f"node '{node_id}' is in the file but not in the metadata - added as a plain node")
                flat[node_id] = new_node(node_id, {})

    # nesting: only what the metadata states; an unknown/self/cyclic parent
    # means "unrecovered", so the node stays top-level
    def parent_of(node_id):
        entry = entries.get(node_id)
        return entry.get("parent") if isinstance(entry, dict) else None

    def acyclic_parent(node_id):
        parent = parent_of(node_id)
        seen = {node_id}
        while parent is not None:
            if parent not in flat or parent in seen or flat[parent]["kind"] == "function":
                return None
            seen.add(parent)
            parent = parent_of(parent)
        return parent_of(node_id)

    def sort_key(node_id):
        entry = entries.get(node_id)
        idx = entry.get("index") if isinstance(entry, dict) else None
        pos = file_order.index(node_id) if node_id in file_order else len(file_order)
        return (idx if isinstance(idx, int) else 10**6, pos)

    top = []
    for node_id in sorted(flat, key=sort_key):
        parent = acyclic_parent(node_id)
        if parent is None:
            if parent_of(node_id) is not None:
                diagnostics.append(f"node '{node_id}' has an unusable parent - placed at the top level")
            top.append(flat[node_id])
        else:
            flat[parent]["child_nodes"].append(flat[node_id])

    # without metadata, file order is the order; with it, keep its numbers
    # and give any node lacking one the next free slot in file order
    fn_nodes = [flat[i] for i in file_order if i in flat and flat[i]["kind"] == "function"]
    taken = [n["order"] for n in flat.values() if isinstance(n.get("order"), int)]
    nxt = (max(taken) if taken else 0) + 1
    for n in fn_nodes:
        if "order" not in n:
            n["order"] = nxt
            nxt += 1

    # a copy runs right after the node it was copied from (when there is metadata, which holds the order numbers)
    if meta:
        for cid, oid in copy_of.items():
            anchor, node = flat.get(oid), flat.get(cid)
            if node and anchor and isinstance(anchor.get("order"), int) and node["kind"] == "function":
                at = anchor["order"] + 1
                for other in flat.values():
                    if other is not node and isinstance(other.get("order"), int) and other["order"] >= at:
                        other["order"] += 1
                node["order"] = at

    # fallback grid for anything without a saved position (flat, deterministic)
    def place(level):
        for index, node in enumerate(level):
            if "canvas_x" not in node:
                node["canvas_x"], node["canvas_y"] = grid_position(index)
                node["_auto_pos"] = (node["canvas_x"], node["canvas_y"])
            place(node["child_nodes"])

    place(top)

    if active not in flat:
        active = next((n["id"] for n in fn_nodes), None)
    return top, active, diagnostics


# --- sidecar file (<code file>.blockliner.json) ------------------------------

SIDECAR_SUFFIX = ".blockliner.json"


def sidecar_path(code_path):
    return code_path + SIDECAR_SUFFIX


def render_sidecar(meta):
    return json.dumps(meta, indent=1, sort_keys=True) + "\n"


def parse_sidecar(text):
    """(meta, diagnostics). Strict: anything wrong -> meta None plus a note
    naming what was wrong, so the caller falls back to the markers."""
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        return None, [f"sidecar file is not valid JSON ({exc}) - ignored, rebuilt from markers"]
    if not isinstance(parsed, dict) or not isinstance(parsed.get("nodes"), dict):
        return None, ["sidecar file has an unexpected shape (no 'nodes' table) - ignored, rebuilt from markers"]
    bad = [k for k, v in parsed["nodes"].items() if not isinstance(v, dict)]
    if bad:
        return None, [f"sidecar entries for {', '.join(sorted(bad)[:5])} are not objects - ignored, rebuilt from markers"]
    return parsed, []


# --- files with no markers at all ------------------------------------------

_ID_BAD = re.compile(r"[^A-Za-z0-9_\-]")


def split_python_top_level(text):
    """Split plain Python into [(name, code)] by top-level def/class; runs of
    other top-level statements (imports, assignments, ...) become
    'top_level' chunks. Order is file order and nothing is dropped.
    Returns None if the text doesn't parse (caller keeps it as one node)."""
    import ast

    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    lines = text.splitlines(keepends=True)
    kinds = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    spans = []  # (name or None, last line number)
    for stmt in tree.body:
        spans.append((stmt.name if isinstance(stmt, kinds) else None, stmt.end_lineno))
    chunks = []
    cursor = 0  # each chunk starts where the previous ended, so decorators/comments stay attached
    for name, end in spans:
        if name is None:
            if chunks and chunks[-1][0] is None:
                chunks[-1][2] = end
            else:
                chunks.append([None, cursor, end])
        else:
            chunks.append([name, cursor, end])
        cursor = end
    if chunks:
        chunks[-1][2] = len(lines)  # trailing blank/comment lines stay attached
    return [(n or "top_level", "".join(lines[a:b])) for n, a, b in chunks]


# --- language-independent split by top-level code ---------------------------
# Rule (no parsing, works for any file type): a line at column 0 that is
# followed by indented lines starts ONE node that runs until the next such
# column-0 line (class/def/fn/function/namespace/if/<html>... - whatever it is).
# A run of consecutive column-0 lines with nothing indented under them is ONE
# node ("top_level"), cut at blank lines: each blank-line-separated group is its own node
# (a group of only imports is named "imports"). Closers at column 0 (}, ), ], </tag>, else, end...) stay
# with the node they close. Blank lines belong to the node above. Nothing is
# dropped: "".join(code) == text.

_CLOSER_RE = re.compile(r"^(?:[}\])]|</|(?:else|elif|except|finally|catch|end|esac|fi|done)\b)")
_ATTACH_RE = re.compile(
    r"^(?:@|//|/\*|\*|#\[|#(?!\s*(?:include|define|undef|import|pragma|if|ifdef|ifndef|else|elif|endif|error|region|endregion)\b))"
)
_NAME_KW_RE = re.compile(
    r"\b(?:class|struct|interface|enum|trait|impl|def|fn|func|function|namespace|module|"
    r"object|type|record|package|mod)\s+([A-Za-z_][A-Za-z0-9_]*)"
)
_GO_METHOD_RE = re.compile(r"\bfunc\s*\([^)]*\)\s*([A-Za-z_][A-Za-z0-9_]*)")
_BEFORE_PAREN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_FIRST_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def chunk_name(header):
    """A readable node name from a block's first line (falls back to 'block')."""
    h = header.strip()
    lucode_command = re.match(r"to\s+([A-Za-z_]\w*)", h)  # Lucode: "to add a b"
    if lucode_command:
        return lucode_command.group(1)
    m = _GO_METHOD_RE.search(h) or _NAME_KW_RE.search(h)
    if m:
        return m.group(1)
    m = _BEFORE_PAREN_RE.search(h)
    if m:
        return m.group(1)
    m = _FIRST_WORD_RE.search(h)
    return m.group(0) if m else "block"


def split_top_level(text):
    """Split any text into [(name, code)] by the column-0 rule above."""
    lines = text.splitlines(keepends=True)
    n = len(lines)

    def col0(i):
        return bool(lines[i].strip()) and not lines[i][0].isspace()

    # triple-quote strings: their lines are never headers
    in_str, inside = None, [False] * n
    for i, ln in enumerate(lines):
        inside[i] = in_str is not None
        for q in ('"""', "'''"):
            c = ln.count(q)
            if c:
                if in_str is None and c % 2 == 1:
                    in_str = q
                elif in_str == q and c % 2 == 1:
                    in_str = None

    def next_nonblank(i):
        j = i + 1
        while j < n and not lines[j].strip():
            j += 1
        return j

    kinds = []  # per line: "head" | "plain" | "cont"
    for i in range(n):
        if inside[i] or not col0(i):
            kinds.append("cont")
        elif _CLOSER_RE.match(lines[i]) or (lines[i].startswith("{") and _after_head(lines, kinds, i)):
            kinds.append("cont")
        else:
            j = next_nonblank(i)
            if j < n and (lines[j][0].isspace() or lines[j].lstrip().startswith("{") or lines[i].rstrip().endswith(("{", ":", "("))):
                kinds.append("head")
            else:
                kinds.append("plain")

    chunks = []  # [name, start, end]
    for i, k in enumerate(kinds):
        if k == "cont":
            if chunks:
                chunks[-1][2] = i + 1
            else:
                chunks.append(["top_level", i, i + 1])
        elif k == "head":
            start = i
            # decorators / comments / attributes right above (no blank line) belong to it
            if chunks and chunks[-1][0] == "top_level":
                prev = chunks[-1]
                while start > prev[1] and _ATTACH_RE.match(lines[start - 1]):
                    start -= 1
                if start == prev[1]:
                    chunks.pop()
                else:
                    prev[2] = start
            elif chunks:
                chunks[-1][2] = start
            chunks.append([chunk_name(lines[i]), start, i + 1])
        else:  # plain
            paragraph_break = i > 0 and not lines[i - 1].strip() and not inside[i - 1]  # a blank line starts the next node
            if chunks and chunks[-1][0] == "top_level" and chunks[-1][2] == i and not paragraph_break:
                chunks[-1][2] = i + 1
            else:
                if chunks:
                    chunks[-1][2] = max(chunks[-1][2], i)
                chunks.append(["top_level", i, i + 1])
    if chunks:
        chunks[-1][2] = n
    out = []
    for name, a, b in chunks:
        code = "".join(lines[a:b])
        if name == "top_level" and all(_IMPORT_RE.match(ln) or not ln.strip() for ln in lines[a:b]):
            name = "imports"
        out.append((name, code))
    return out


_MD_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
_MD_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_MD_SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
_MD_NOT_TEXT = re.compile(r"^ {0,3}(?:[-*+>|]|\d+[.)]\s|#|<!--)")
MARKDOWN_LANGUAGES = ("markdown",)


def heading_name(text, taken):
    """A node name from a heading: lowercase words joined by _, unique among `taken` (which it updates)."""
    base = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:40].strip("_") or "section"
    name, n = base, 2
    while name in taken:
        name = f"{base}_{n}"
        n += 1
    taken.add(name)
    return name


def split_markdown(text):
    """Split Markdown into [(name, text)]: a node per heading (# to ######, or a line underlined with === or ---), named
    after the heading; text before the first heading is "intro". Headings inside fenced code blocks don't count. The
    pieces join back into exactly `text`. [] when there is no heading (the caller keeps the file as one node)."""
    lines = text.splitlines(keepends=True)
    starts, fence = [], None  # starts: [(line index, heading text)]
    for i, line in enumerate(lines):
        m = _MD_FENCE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        atx = _MD_ATX.match(line.rstrip("\r\n"))
        if atx:
            starts.append((i, atx.group(2) or ""))
            continue
        if (
            i + 1 < len(lines)
            and line.strip()
            and _MD_SETEXT.match(lines[i + 1].rstrip("\r\n"))
            and not _MD_NOT_TEXT.match(line)
            and (i == 0 or not lines[i - 1].strip() or (starts and starts[-1][0] == i - 1))
        ):
            starts.append((i, line.strip()))
    if not starts:
        return []
    taken, out = set(), []
    if starts[0][0] > 0 and "".join(lines[: starts[0][0]]).strip():
        out.append((heading_name("intro", taken), "".join(lines[: starts[0][0]])))
    elif starts[0][0] > 0:
        starts[0] = (0, starts[0][1])  # only blank lines before the first heading: they go with it
    for k, (i, title) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        out.append((heading_name(title, taken), "".join(lines[i:end])))
    return out


def split_for_language(text, language):
    """How an unmarked file is cut into nodes: Markdown by headings, everything else by top-level code."""
    if language in MARKDOWN_LANGUAGES:
        return split_markdown(text)
    return split_top_level(text)


_IMPORT_RE = re.compile(r"(?:import|from)\s+\S|#\s*include\b|using\s+\S|use\s+\S|require\s*\(|const\s+\w+\s*=\s*require")


def _after_head(lines, kinds, i):
    """Allman style: a column-0 '{' right under a header (blank lines between
    are fine) belongs to that header."""
    j = i - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    return j >= 0 and kinds[j] == "head"


def unique_ids(names):
    """Safe, unique node ids for a run of names (a repeat gets _2, _3, ...), in order."""
    used, out = set(), []
    for name in names:
        base = _ID_BAD.sub("_", name) or "node"
        node_id, n = base, 2
        while node_id in used:
            node_id, n = f"{base}_{n}", n + 1
        used.add(node_id)
        out.append(node_id)
    return out


def wrap_with_markers(chunks, token="#"):
    """[(name, code)] -> marker-wrapped text with unique safe ids."""
    out = []
    for node_id, (_name, code) in zip(unique_ids(n for n, _c in chunks), chunks):
        start, end = node_marker_lines(node_id, token)
        if code and not code.endswith("\n"):
            code += "\n"
        out.append(f"{start}\n{code}{end}\n")
    return "".join(out)


# --- Python classes: the class line + its attributes, and one node per method ----------
# A class node (kind "class") holds a "<Name>_header" node (the `class` line, docstring and
# class attributes) and one node per method. A method node holds its code WITHOUT the class
# indent (so it imports into real blocks) and has `indent` = the width that is added back when
# code is generated, so the generated file is exactly the original text.

_DEF_RE = re.compile(r"(?:async\s+def|def)\s+([A-Za-z_][A-Za-z0-9_]*)")
_CLASS_RE = re.compile(r"(?:@.*\n|\s*\n|\s*#.*\n)*class\s+([A-Za-z_][A-Za-z0-9_]*)")


def _inside_strings(lines):
    in_str, inside = None, [False] * len(lines)
    for i, ln in enumerate(lines):
        inside[i] = in_str is not None
        for q in ('"""', "'''"):
            c = ln.count(q)
            if c and c % 2 == 1:
                in_str = q if in_str is None else (None if in_str == q else in_str)
    return inside


def split_class_methods(code):
    """Python class text -> (class name, header code, [(method name, code, indent width)]), or None when it
    is not a class with at least one method indented by spaces. "".join of the pieces is `code`."""
    m = _CLASS_RE.match(code)
    if not m:
        return None
    lines = code.splitlines(keepends=True)
    inside = _inside_strings(lines)
    head = next((i for i, ln in enumerate(lines) if ln.startswith("class ")), None)
    if head is None:
        return None
    body = [i for i in range(head + 1, len(lines)) if lines[i].strip() and not inside[i]]
    if not body:
        return None
    width = len(lines[body[0]]) - len(lines[body[0]].lstrip(" \t"))
    if width == 0 or lines[body[0]][:width] != " " * width:
        return None
    pad = " " * width

    def is_head(i):
        ln = lines[i]
        return (
            not inside[i] and ln.startswith(pad) and not ln[width : width + 1].isspace() and (ln[width] == "@" or _DEF_RE.match(ln[width:]))
        )

    def is_deco(i):
        return lines[i].startswith(pad) and lines[i][width:].startswith("@")

    cuts = []  # (first line of the method incl. decorators/comments, its def line)
    for i in body:
        if not is_head(i) or (i - 1 > head and is_deco(i - 1) and not inside[i - 1]):
            continue  # not a head, or a def under a decorator already counted
        j = i
        while j - 1 > head and lines[j - 1].startswith(pad) and lines[j - 1][width:].startswith("#"):
            j -= 1  # comment lines right above belong to the method
        cuts.append((j, i))
    if not cuts:
        return None
    first = cuts[0][0]
    out = []
    for n, (a, _i) in enumerate(cuts):
        end = cuts[n + 1][0] if n + 1 < len(cuts) else len(lines)
        dm = next(_DEF_RE.match(lines[k][width:]) for k in range(a, end) if _DEF_RE.match(lines[k][width:]))
        out.append((dm.group(1), dedent_code("".join(lines[a:end]), pad), width))
    return m.group(1), "".join(lines[:first]), out


def wrap_with_classes(chunks, token="#", language="python"):
    """Like wrap_with_markers, but each Python class with methods becomes a class node holding a header
    node and one node per method (see above). Without such a class the result is wrap_with_markers'."""
    split = [split_class_methods(code) if language == "python" and name not in ("top_level", "imports") else None for name, code in chunks]
    if not any(split):
        return wrap_with_markers(chunks, token)
    names = []
    for (name, _code), sp in zip(chunks, split):
        names.append(name)
        if sp:
            names.append(name + "_header")
            names.extend(mn for mn, _c, _w in sp[2])
    ids = iter(unique_ids(names))
    entries, text, order = {}, [], 0

    def add_fn(node_id, name, code, parent, index, indent):
        nonlocal order
        order += 1
        entry = {"name": name, "kind": "function", "parent": parent, "index": index, "order": order}
        if indent:
            entry["indent"] = indent
        entries[node_id] = entry
        start, end = node_marker_lines(node_id, token)
        pad = " " * indent
        shown = "".join((pad + ln if ln.strip() else ln) for ln in code.splitlines(keepends=True))
        if shown and not shown.endswith("\n"):
            shown += "\n"
        text.append(f"{start}\n{shown}{end}\n")

    for top, ((name, code), sp) in enumerate(zip(chunks, split)):
        node_id = next(ids)
        if not sp:
            add_fn(node_id, name, code, None, top, 0)
            continue
        entries[node_id] = {"name": name, "kind": "class", "parent": None, "index": top}
        add_fn(next(ids), name + "_header", sp[1], node_id, 0, 0)
        for k, (mname, mcode, width) in enumerate(sp[2], start=1):
            add_fn(next(ids), mname, mcode, node_id, k, width)
    meta = {"v": META_VERSION, "language": language, "nodes": entries}
    return "".join(text) + render_meta_block(meta, token)
