# Blockliner: tests/test_source_map.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The source map (pure part): spans, lookups both ways, the two views (clean / shown), nested blocks."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import source_map as sm

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def main():
    check("count_lines", [sm.count_lines(t) for t in ("", "a", "a\n", "a\nb\n", "a\n\nb")] == [0, 1, 1, 2, 3])

    # head: 2 lines of imports; node A: 3 lines (a block of 1, an if of 2 with 1 child); node B: 1 line; tail 1 line
    kid = sm.BlockSource((1, 0), "print(2)\n")
    a = sm.NodeSource(
        "A",
        "x = 1\nif x:\n    print(2)\n",
        [sm.BlockSource((0,), "x = 1\n"), sm.BlockSource((1,), "if x:\n    print(2)\n", (kid,))],
    )
    b = sm.NodeSource("B", "y = 2\n", [sm.BlockSource((0,), "y = 2\n")])
    m = sm.build(2, [a, b], 1)
    check("the map holds all lines", m.total == 2 + 3 + 1 + 1 and m.ok)
    check("node A is lines 3-5", tuple(m.node_span("A")[3:]) == (3, 5))
    check("node B is line 6", tuple(m.node_span("B")[3:]) == (6, 6))
    check("block (0,) of A is line 3", tuple(m.block_span("A", (0,))[3:]) == (3, 3))
    check("block (1,) of A is lines 4-5", tuple(m.block_span("A", (1,))[3:]) == (4, 5))
    check("the child block is line 5", tuple(m.block_span("A", (1, 0))[3:]) == (5, 5))
    check("a head line belongs to no node", m.at_line(1) == [] and m.node_at(2) is None)
    check("a tail line belongs to no node", m.at_line(7) == [])
    inner = m.innermost(5)
    check(
        "line 5: node, block, child, innermost is the child", [s.path for s in m.at_line(5)] == [(), (1,), (1, 0)] and inner.path == (1, 0)
    )
    check("line 4 is the if, not its child", m.innermost(4).path == (1,))
    check("node_at", m.node_at(3) == "A" and m.node_at(6) == "B")
    check("blocks_of", len(m.blocks_of("A")) == 3 and len(m.blocks_of("B")) == 1)

    # shown view: a marker line above and below every node
    # clean: 1 imp, 2 imp, 3 4 5 (A), 6 (B), 7 tail
    # shown: 1 imp, 2 imp, 3 [A start], 4 5 6 (A), 7 [A end], 8 [B start], 9 (B), 10 [B end], 11 tail
    check("shown_line", [m.shown_line(n) for n in range(1, 8)] == [1, 2, 4, 5, 6, 9, 11])
    check("clean_line is the inverse", [m.clean_line(s) for s in (1, 2, 4, 5, 6, 9, 11)] == [1, 2, 3, 4, 5, 6, 7])
    check("a marker line has no clean line", [m.clean_line(s) for s in (3, 7, 8, 10)] == [None] * 4)
    check("past the code has no clean line", m.clean_line(40) is None and m.clean_line(0) is None)
    check("round trip every line", all(m.clean_line(m.shown_line(n)) == n for n in range(1, m.total + 1)))

    # an empty node still puts its markers in the panel
    e = sm.NodeSource("E", "", None)
    m2 = sm.build(0, [e, sm.NodeSource("F", "z = 3\n", None)])
    check("an empty node has an empty span and shifts what follows", m2.shown_line(1) == 4 and m2.clean_line(4) == 1)
    check("no blocks when none given", m2.blocks_of("F") == [] and m2.node_span("F").start == 1)

    # blocks that do not add up to the node text are left out (node level stays)
    odd = sm.NodeSource("O", "a\nb\n", [sm.BlockSource((0,), "a\n")])
    m3 = sm.build(0, [odd])
    check("blocks that miss lines are dropped, the node stays", m3.blocks_of("O") == [] and m3.node_span("O").end == 2)

    # indentation of children: found without comparing indent; two children in order; a block that writes nothing
    parent = "for i in r:\n    a = 1\n\n    b = 2\n"
    kids = (sm.BlockSource((0, 0), "a = 1\n"), sm.BlockSource((0, 1), ""), sm.BlockSource((0, 2), "b = 2\n"))
    m4 = sm.build(0, [sm.NodeSource("L", parent, [sm.BlockSource((0,), parent, kids)])])
    check(
        "children found by their lines", tuple(m4.block_span("L", (0, 0))[3:]) == (2, 2) and tuple(m4.block_span("L", (0, 2))[3:]) == (4, 4)
    )
    check("a block that writes nothing has no span", m4.block_span("L", (0, 1)) is None)
    gone = (sm.BlockSource((0, 0), "not here\n"),)
    m5 = sm.build(0, [sm.NodeSource("L", parent, [sm.BlockSource((0,), parent, gone)])])
    check(
        "children not found: the parent block stays, no child spans",
        m5.block_span("L", (0,)) is not None and m5.block_span("L", (0, 0)) is None,
    )

    # the same line twice: children are taken in order, the second one matches the second line
    twice = "while t:\n    go()\n    go()\n"
    k2 = (sm.BlockSource((0, 0), "go()\n"), sm.BlockSource((0, 1), "go()\n"))
    m6 = sm.build(0, [sm.NodeSource("T", twice, [sm.BlockSource((0,), twice, k2)])])
    check("equal children keep their order", m6.block_span("T", (0, 0)).start == 2 and m6.block_span("T", (0, 1)).start == 3)

    check("an empty map answers", sm.SourceMap().at_line(1) == [] and sm.SourceMap().clean_line(1) is None)

    if FAILURES:
        print(f"\nFAILED ({len(FAILURES)}): {FAILURES}")
        sys.exit(1)
    print("\nAll source-map checks passed")


if __name__ == "__main__":
    main()
