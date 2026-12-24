# Blockliner: source_map.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Which lines of generated code came from which node and block, and the way back (pure, no Tk).

The code generator already knows, while it writes a node or a block, which lines that was. This module keeps the
answer. It holds ids and numbers only (no widgets), so any front-end can use it; see docs/v3-design.md section 6.

A *span* is a run of lines of the generated code (1-based, both ends included):
    Span(kind, node_id, path, start, end)
`kind` is "node" or "block". For a node `path` is (); for a block it is the index path inside the node: (2,) is the
third block, (2, 0) its first child, (2, 0, 1) that child's second child. A path is only good for the code it was made
from: the map is made again whenever code is generated.

Two views of the same code exist, because the Code panel can show node marker lines around every node:
    clean  the code as Run and Export use it (no marker lines)
    shown  the code as the panel displays it (one marker line above and one below every node)
`shown_line` and `clean_line` convert; every other method works in the clean view.
"""

from bisect import bisect_left, bisect_right
from typing import NamedTuple


class Span(NamedTuple):
    kind: str
    node_id: str
    path: tuple
    start: int
    end: int


class BlockSource(NamedTuple):
    """One block as the generator wrote it on its own: its text and the blocks inside it."""

    path: tuple
    text: str
    children: tuple = ()


class NodeSource(NamedTuple):
    """One node's generated text and (when they could be told apart) its blocks. blocks=None: node level only."""

    node_id: str
    text: str
    blocks: object = None


def count_lines(text):
    """Lines in a piece of generated code: "a\\nb\\n" is 2, "a\\nb" is 2, "" is 0."""
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


class SourceMap:
    def __init__(self, spans=(), total=0, ok=True):
        spans = list(spans)
        nodes = [s for s in spans if s.kind == "node"]  # in the order the code is written (an empty node ends before it starts)
        self.spans = sorted(spans, key=lambda s: (s.start, -s.end, len(s.path)))
        self.total = total  # lines of generated code
        self.ok = ok  # False: the code could not be matched to the nodes, the map is empty
        self._node_order = nodes
        self._starts = [s.start for s in nodes]
        self._ends = [s.end for s in nodes]
        self._by_node = {s.node_id: s for s in nodes}
        self._by_block = {(s.node_id, s.path): s for s in self.spans if s.kind == "block"}

    # ---- clean view -------------------------------------------------------------------------------
    def node_span(self, node_id):
        return self._by_node.get(node_id)

    def block_span(self, node_id, path):
        return self._by_block.get((node_id, tuple(path)))

    def at_line(self, line):
        """Every span that holds `line`, the node first and the innermost block last."""
        found = [s for s in self.spans if s.start <= line <= s.end]
        return sorted(found, key=lambda s: (s.kind != "node", len(s.path)))

    def innermost(self, line):
        spans = self.at_line(line)
        return spans[-1] if spans else None

    def node_at(self, line):
        spans = self.at_line(line)
        return spans[0].node_id if spans else None

    def blocks_of(self, node_id):
        return [s for s in self.spans if s.kind == "block" and s.node_id == node_id]

    # ---- shown view (node marker lines in the Code panel) -----------------------------------------
    def _shift(self, line):
        """Marker lines above a clean line: each node puts one above its first line and one below its last."""
        return bisect_right(self._starts, line) + bisect_left(self._ends, line)

    def shown_line(self, line):
        return line + self._shift(line)

    def clean_line(self, shown):
        """The clean line at a line of the panel text, or None when that line is a marker or past the code."""
        low, high = 1, max(self.total, 0)
        while low <= high:
            mid = (low + high) // 2
            here = mid + self._shift(mid)
            if here == shown:
                return mid
            if here < shown:
                low = mid + 1
            else:
                high = mid - 1
        return None


def _nonblank(text):
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def locate_children(parent_text, children):
    """Where each child block's lines sit inside its parent's text: [(first, last)] as 0-based line numbers of the
    parent, or None when they cannot be found in order. The parent writes its children indented (or inside braces), so
    lines are compared without their indentation, one child after the other."""
    plines = parent_text.splitlines()
    cursor, out = 0, []
    for child in children:
        want = _nonblank(child.text)
        if not want:
            out.append(None)  # a block that writes nothing has no lines
            continue
        j = cursor
        while j < len(plines) and plines[j].strip() != want[0]:
            j += 1
        if j >= len(plines):
            return None
        k, matched, last = j, 0, j
        while k < len(plines) and matched < len(want):
            if plines[k].strip():
                if plines[k].strip() != want[matched]:
                    break
                matched += 1
                last = k
            k += 1
        if matched < len(want):
            return None
        out.append((j, last))
        cursor = last + 1
    return out


def _add_blocks(spans, node_id, parent_start, parent_text, blocks):
    """Spans for the child blocks of one parent whose first line is `parent_start` (clean view)."""
    places = locate_children(parent_text, blocks)
    if places is None:
        return
    for block, place in zip(blocks, places):
        if place is None:
            continue
        first, last = parent_start + place[0], parent_start + place[1]
        spans.append(Span("block", node_id, block.path, first, last))
        if block.children:
            _add_blocks(spans, node_id, first, "\n".join(parent_text.splitlines()[place[0] : place[1] + 1]), block.children)


def build(head_lines, nodes, tail_lines=0):
    """The map of code made of `head_lines` lines of wrapper (imports, includes), then each NodeSource in order, then
    `tail_lines` lines of closing wrapper. Blocks are mapped when their own lines add up to the node's lines."""
    spans, cursor = [], head_lines
    for node in nodes:
        n = count_lines(node.text)
        start, end = cursor + 1, cursor + n
        spans.append(Span("node", node.node_id, (), start, end))
        blocks = node.blocks
        if blocks and sum(count_lines(b.text) for b in blocks) == n:
            line = start
            for block in blocks:
                size = count_lines(block.text)
                if size:
                    spans.append(Span("block", node.node_id, block.path, line, line + size - 1))
                    if block.children:
                        _add_blocks(spans, node.node_id, line, block.text, block.children)
                line += size
        cursor = end
    return SourceMap(spans, cursor + tail_lines)
