# Blockliner: codebuilder_api.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The part of Code Builder the UI designer is allowed to use.

The designer reads and changes one function node of the open file. It goes
through this class instead of reaching into the app's tab list, so Code
Builder's internals can change without touching the designer, and a test can
check that it doesn't look inside. No Tk imports here.
"""

import re
import uuid

from nodes_model import make_node, next_order


class CodeBuilderFacade:
    def __init__(self, app):
        self._app = app

    # ---- where we are -------------------------------------------------------
    def available(self):
        return bool(getattr(self._app, "tabs", None))

    def in_node_view(self):
        return getattr(self._app, "view_mode", None) == "node"

    def _tab(self):
        return self._app.tabs[self._app.active_tab_index]

    def language(self):
        return self._tab()["language"]

    def active_node(self):
        """The node open in the editor (a function node)."""
        return self._app.get_active_node(self._tab())

    def python_command(self):
        """The Python the user chose in Settings (the app may be a packaged build with no python of its own)."""
        return (getattr(self._app, "settings", None) or {}).get("python_command") or "python3"

    def ui_pack(self):
        """The UI pack of the open node (its own UI library), or the file's default, or None."""
        node = self.active_node()
        pid = (node.get("ui") or {}).get("pack") if isinstance(node, dict) and isinstance(node.get("ui"), dict) else None
        return self._app.ui_pack_for(self.language(), pid)

    def context(self):
        """(node, pack) of the open node."""
        return self.active_node(), self.ui_pack()

    # ---- other nodes ----------------------------------------------------------
    def function_nodes(self, exclude=None):
        """Function-kind nodes of the open file (any depth), except `exclude`."""
        return [n for n, _p in self._app.iter_tab_nodes(self._tab()) if n.get("kind", "function") == "function" and n is not exclude]

    def add_function_node(self, base_name):
        """Add an empty function node named after `base_name` (made unique and
        a valid identifier) next to the others; returns its id."""
        tab = self._tab()
        taken = {n["name"] for n, _p in self._app.iter_tab_nodes(tab)}
        base = re.sub(r"\W+", "_", base_name).strip("_")
        name, i = base, 2
        while name in taken:
            name, i = f"{base}_{i}", i + 1
        node = make_node(name, node_id=str(uuid.uuid4())[:8], kind="function", blocks=[], order=next_order(tab["nodes"]))
        tab["nodes"].append(node)
        return node["id"]

    def open_node(self, node_id):
        """Show another node of the open file in the editor."""
        self._app.open_node(node_id)

    def take_pending_selection(self):
        """The widget the Nodes layer asked the designer to select (once), or None."""
        return self._app.__dict__.pop("_ui_pending_sel", None)

    def show_behaviour(self):
        """Show what the open UI window's widgets do (events and their blocks)."""
        self._app.show_ui_behaviour()

    # ---- code -----------------------------------------------------------------
    def handler_resolver(self):
        """id -> the function name an event handler id stands for (or None)."""
        return self._app._ui_handler_resolver(self._tab())

    def raw_code_text(self, node):
        """The node's code as one text, or None unless it is only raw-code blocks."""
        raw_id = self._app.get_raw_code_block_id(self.language())
        if not raw_id or not node.get("blocks"):
            return None
        param = self._app.get_raw_code_param_name(raw_id)
        if any(b != raw_id for b, _p in node["blocks"]):
            return None
        return "\n".join(str(p.get(param, "")) for _b, p in node["blocks"])

    def node_code_text(self, node):
        """All of the node's code as one text, whatever blocks it is made of."""
        return self.raw_code_text(node) or self._app.generate_code_for_node(node, self.language()).rstrip("\n")

    def split_into_blocks(self, node):
        """Turn a node that is only raw code into real, editable blocks. Done only when the blocks write exactly the
        same code (blank lines aside), so nothing can change by looking at it differently. True when it was done."""
        text = self.raw_code_text(node)
        if not text or self.language() != self._app.current_language:
            return False
        blocks, _matched, _raw = self._app.import_code_to_blocks(text)

        def lines(code):
            return [line.rstrip() for line in code.splitlines() if line.strip()]

        written = self._app.generate_code_for_node(dict(node, blocks=blocks, ui=None), self.language())
        if not blocks or lines(written) != lines(text):
            return False
        node["blocks"][:] = blocks  # in place: the app keeps this same list as project_blocks
        return True

    def regenerate(self):
        """Rewrite the generated code of attached UI nodes and show it."""
        self._app.regenerate_ui_nodes()
        self._app.update_generated_code()

    def forget_generated(self, node):
        """Drop what was remembered about the node's last generated code
        (after the designer takes a node back)."""
        self._app.__dict__.setdefault("_ui_last_blocks", {}).pop((id(self._tab()), node["id"]), None)

    # ---- state ------------------------------------------------------------------
    def mark_dirty(self):
        self._app.mark_active_tab_dirty()
