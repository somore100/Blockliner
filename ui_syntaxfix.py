# Blockliner: ui_syntaxfix.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Offer to repair a syntax error after a run (the pure part is syntax_fix.py).

`plan_syntax_fix(ran_code)` says which node owns the broken line and what that node's code would become;
`apply_syntax_fix(plan)` puts it in as one undoable step, the same way Apply AI Changes does. Frozen and window
layout nodes are refused, and nothing is offered if the blocks changed since the run."""

import syntax_fix
import ui_node
from nodes_model import is_protected, sorted_function_nodes


class SyntaxFixMixin:
    def plan_syntax_fix(self, ran_code):
        """(plan dict, "") when a repair can be offered; (None, reason or "") otherwise ("" = nothing to say)."""
        self.sync_active_tab_state()
        tab = self.tabs[self.active_tab_index]
        if tab.get("language") != "python":
            return None, ""
        with self._language_scope("python"):
            clean = self.generate_code_for_tab(tab, "python")
        if clean.rstrip() != ran_code.rstrip():
            return None, "The blocks changed since that run, so no fix is offered."
        fix = syntax_fix.suggest(clean)
        if fix is None:
            return None, ""
        nodes = tab.get("nodes") or []
        with self._language_scope("python"):
            chunks, _ = self._portable_chunks(nodes, "python", "", self.get_comment_token("python"))
        body = "".join(c[1] for c in chunks)
        if not body or not clean.endswith(body):
            return None, ""
        line = clean[: len(clean) - len(body)].count("\n") + 1
        ranges = []
        for node, chunk in zip(sorted_function_nodes(nodes), chunks):
            size = chunk[1].count("\n") + (0 if chunk[1].endswith("\n") else 1)
            ranges.append((node, line, line + size - 1, chunk[1]))
            line += size
        hit = syntax_fix.node_at([(i, a, b) for i, (_n, a, b, _c) in enumerate(ranges)], fix.line)
        if hit is None:
            return None, f"Line {fix.line} is outside the nodes (the imports), so it is left for you."
        node, first, _last, code = ranges[hit[0]]
        name = node.get("name") or node.get("id")
        if is_protected(node):
            return None, f"Line {fix.line} is in '{name}', which is locked or frozen, so no fix is offered."
        if ui_node.is_ui_node(node):
            return None, ""
        lines = code.split("\n")
        lines[fix.line - first] = fix.new
        return {"fix": fix, "node": node, "name": name, "new_code": "\n".join(lines), "line_in_node": fix.line - first + 1}, ""

    def apply_syntax_fix(self, plan):
        """True when applied. The node's blocks are rebuilt from the repaired code; if they would not regenerate it
        exactly, nothing changes."""
        tab = self.tabs[self.active_tab_index]
        node = plan["node"]
        if self.get_raw_code_block_id("python") is None:
            return False
        with self._language_scope("python"):
            blocks = self.import_code_to_blocks(plan["new_code"])[0]
            regenerated = self.generate_code_for_node(dict(node, blocks=blocks), "python")
        if regenerated.rstrip() != plan["new_code"].rstrip():
            return False
        self.record_project_undo(f"Fix syntax in {plan['name']}")
        node["blocks"] = blocks
        if tab.get("active_node_id") == node.get("id") or self.get_active_node(tab) is node:
            self.project_blocks = node["blocks"]
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        self.update_generated_code()
        self.show_change_bar(f"Fixed {plan['fix'].why} in '{plan['name']}' (line {plan['line_in_node']})")
        return True
