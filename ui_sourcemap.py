# Blockliner: ui_sourcemap.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The source map of a tab: which lines of its generated code came from which node and block (see source_map.py).

Made from the same pieces code generation uses, then checked against the code it generated: when the nodes' text
does not add up to that code, the map is empty (`ok` False) rather than wrong."""

import source_map
from nodes_model import skipped_names, sorted_function_nodes


class SourceMapMixin:
    def source_map_for_tab(self, tab, lang=None):
        """The SourceMap of `tab`'s generated code (reused while nothing changed, like the code itself)."""
        if lang is None:
            lang = tab["language"]
        key = self._code_key(tab, lang)
        return self._code_cache(key and ("map",) + key, lambda: self._build_source_map(tab, lang))

    def active_source_map(self):
        """The map of the active tab, or None when there is no tab."""
        tabs = getattr(self, "tabs", None)
        if not tabs:
            return None
        tab = tabs[self.active_tab_index]
        return self.source_map_for_tab(tab, tab.get("language") or getattr(self, "current_language", "python"))

    def _build_source_map(self, tab, lang):
        nodes = tab.get("nodes") or []
        clean = self.generate_code_for_tab(tab, lang)
        if not nodes:
            return source_map.SourceMap((), source_map.count_lines(clean))
        indent = self.WRAPPER_INDENT.get(lang, "")
        chunks, _hashes = self._portable_chunks(nodes, lang, indent, self.get_comment_token(lang))
        order = list(sorted_function_nodes(nodes))
        body = "".join(c[1] for c in chunks)
        tail = self.WRAPPER_TAIL.get(lang, "")
        if len(order) != len(chunks) or not (clean.endswith(body + tail) and len(clean) >= len(body) + len(tail)):
            return source_map.SourceMap((), source_map.count_lines(clean), ok=False)
        head = clean[: len(clean) - len(body) - len(tail)]
        skipped = skipped_names(nodes)
        sources = []
        for node, chunk in zip(order, chunks):
            blocks = self._block_sources(self._node_blocks_plain(node, skipped, lang), lang, ())
            sources.append(source_map.NodeSource(node["id"], chunk[1], blocks))
        return source_map.build(source_map.count_lines(head), sources, source_map.count_lines(tail))

    def _block_sources(self, entries, lang, path):
        """BlockSource for each block of a list, each rendered on its own."""
        out = []
        for i, entry in enumerate(entries):
            block_id, params = entry
            here = path + (i,)
            text = "".join(self.render_block_list([entry], lang))
            kids = ()
            if isinstance(params, dict) and params.get("_children"):
                kids = tuple(self._block_sources(params["_children"], lang, here))
            out.append(source_map.BlockSource(here, text, kids))
        return out
