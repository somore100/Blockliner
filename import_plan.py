# Blockliner: import_plan.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What importing several files as nodes would make, worked out before anything is created. Pure (no Tk).

A FilePlan holds one source file and the nodes it would become under a split strategy; each node can be left out,
renamed, or merged with the next one. The preview dialog (ui_importfiles) edits these plans; marked_text() turns a plan
into the node-marker text the app already opens (portable.py), so what is shown is what is made."""

import os

import portable

STRATEGIES = (
    ("definitions", "A node per function or class (a class's methods get their own nodes)"),
    ("classes", "A node per function or class (a class stays one node)"),
    ("file", "One node per file (no mapping)"),
)
DEFAULT_STRATEGY = "definitions"
PLAIN_NAMES = ("top_level", "imports")  # nodes that are runs of plain code, never a class or function


def stem_of(rel):
    return os.path.splitext(os.path.basename(rel))[0] or "main"


def count_lines(code):
    return code.count("\n") + (1 if code and not code.endswith("\n") else 0)


def chunks_for(text, language, strategy, stem):
    """[(name, code)] for a file's text. Nothing is dropped: the code of the chunks put together is the text."""
    if not text.strip():
        return []
    if strategy == "file":
        return [(stem, text)]
    return portable.split_for_language(text, language) or [(stem, text)]


def class_children(name, code, language, strategy):
    """[(name, code)] shown under a class node: its header and methods, as the import will make them. [] otherwise."""
    if strategy != "definitions" or language != "python" or name in PLAIN_NAMES:
        return []
    parts = portable.split_class_methods(code)
    if not parts:
        return []
    _cls, header, methods = parts
    return [(f"{name}_header", header)] + [(m_name, m_code) for m_name, m_code, _w in methods]


class NodePlan:
    def __init__(self, name, code, children=()):
        self.name, self.code, self.children, self.include = name, code, list(children), True

    @property
    def lines(self):
        return count_lines(self.code)


class FilePlan:
    """One source file: `entry` is a project_scan row, `text` its content."""

    def __init__(self, entry, text, strategy=DEFAULT_STRATEGY):
        self.entry, self.text = entry, text
        self.path, self.rel, self.language = entry["path"], entry["rel"], entry["language"]
        self.title = os.path.basename(self.rel)  # the tab's name
        self.include = True
        self.edited = False  # renamed, merged or left out by hand: changing the strategy would lose that
        self.nodes, self.strategy = [], strategy
        self.split(strategy)

    @property
    def stem(self):
        return stem_of(self.rel)

    def split(self, strategy):
        self.strategy, self.edited = strategy, False
        self.nodes = [
            NodePlan(name, code, class_children(name, code, self.language, strategy))
            for name, code in chunks_for(self.text, self.language, strategy, self.stem)
        ]

    def chosen(self):
        """The nodes that will be made (none when the whole file is left out)."""
        return [n for n in self.nodes if n.include] if self.include else []

    def rename(self, index, name):
        name = (name or "").strip()
        if name and 0 <= index < len(self.nodes) and name != self.nodes[index].name:
            self.nodes[index].name, self.edited = name, True
            return True
        return False

    def can_merge(self, index):
        """A node can be merged with the next one unless either holds a class that is split into methods."""
        if not 0 <= index < len(self.nodes) - 1:
            return False
        return not (self.nodes[index].children or self.nodes[index + 1].children)

    def merge_with_next(self, index):
        if not self.can_merge(index):
            return False
        first, second = self.nodes[index], self.nodes[index + 1]
        code = first.code if first.code.endswith("\n") or not first.code else first.code + "\n"
        first.code = code + second.code
        first.include = first.include or second.include
        if first.name in PLAIN_NAMES and second.name not in PLAIN_NAMES:
            first.name = second.name  # code that ends up holding a definition is named after it
        del self.nodes[index + 1]
        self.edited = True
        return True

    def marked_text(self, token="#"):
        """The chosen nodes as node-marker text (what portable.rebuild_nodes reads), or "" when none."""
        chunks = [(n.name, n.code) for n in self.chosen()]
        if not chunks:
            return ""
        if self.strategy == "definitions":
            return portable.wrap_with_classes(chunks, token, self.language)
        return portable.wrap_with_markers(chunks, token)


def tally(plans, usable=None):
    """(files, nodes, lines) that Create would make; `usable(plan)` can leave files out (another language)."""
    files = nodes = lines = 0
    for plan in plans:
        chosen = plan.chosen() if usable is None or usable(plan) else []
        if chosen:
            files += 1
            nodes += len(chosen)
            lines += sum(n.lines for n in chosen)
    return files, nodes, lines
