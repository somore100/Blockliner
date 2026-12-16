# Blockliner: tests/test_markdown_import.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Markdown import: one node per heading, lines kept exactly (blank lines become Blank Line blocks). Run under Xvfb."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import portable

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


DOC = (
    "Some words before any heading.\n\n"
    "# My notes\n\nFirst line.\nSecond line with a break  \nThird line.\n\n"
    "## Todo\n- [ ] buy milk\n- [x] write code\n- plain bullet\n  - nested\n1. first\n\n> quoted\n\n"
    "```python\n# not a heading\nprint(1)\n```\n\n"
    "Setext Title\n============\n\n\tindented by a tab\n[a link](https://example.com)\n\n---\n\n"
    "# My notes\nagain\n"
)


def pure():
    chunks = portable.split_markdown(DOC)
    names = [n for n, _ in chunks]
    check("a node per heading, text before the first is intro", names == ["intro", "my_notes", "todo", "setext_title", "my_notes_2"])
    check("a # line inside a code fence is not a heading", not any(n == "not_a_heading" for n in names))
    check("the pieces join back into the exact text", "".join(c for _, c in chunks) == DOC)
    check("a --- rule after a blank line is not a heading", "---\n" in dict(chunks)["setext_title"])
    check("no heading: no split", portable.split_markdown("just text\nmore text\n") == [])
    check("blank lines before the first heading go with it", portable.split_markdown("\n\n# A\nx\n") == [("a", "\n\n# A\nx\n")])
    check("closing #s are not part of the name", portable.split_markdown("## Install ##\nx\n")[0][0] == "install")
    md = ["<!--", "-->"]
    example = "# $$$blockliner:node:a$$$ start\n"
    check("a marker in the language's own comment counts", portable.marker_match("<!-- $$$blockliner:node:a$$$ start -->\n", md))
    check("an indented one too", portable.marker_match("    <!-- $$$blockliner:node:a$$$ end -->", md))
    check("a #-marker shown as an example in Markdown does not", portable.marker_match(example, md) is None)
    check("nor one inside other text", portable.marker_match("see <!-- $$$blockliner:node:a$$$ start --> here", md) is None)
    check("without a token any marker counts (as before)", portable.marker_match(example) is not None)
    check("Python's own markers still count", portable.marker_match(example, "#") is not None)
    text = (
        "<!-- $$$blockliner:node:n$$$ start -->\n```\n" + example + "x\n# $$$blockliner:node:a$$$ end\n```\nafter\n"
        "<!-- $$$blockliner:node:n$$$ end -->\n"
    )
    nodes, _meta, _d = portable.parse_portable(text, token=md)
    check(
        "parsing keeps the example lines and the text after them",
        len(nodes) == 1 and "after" in nodes[0]["code"] and example in nodes[0]["code"],
    )
    stripped = portable.strip_portable(text, md)
    check("stripping keeps the example lines", example in stripped and "<!--" not in stripped)
    check(
        "other languages still split by code",
        portable.split_for_language("def f():\n    pass\n", "python") == portable.split_top_level("def f():\n    pass\n"),
    )


def window():
    try:
        from tkinter import messagebox
        from ui import BlocklinerUI
    except ImportError:
        return
    messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: "ok"
    app = BlocklinerUI(initial_lang="markdown", languages_path="languages")
    app.save_app_settings = lambda: None
    try:
        app.update()
        app.open_text_as_nodes(DOC)
        app.update()
        tab = app.tabs[app.active_tab_index]
        nodes = [n for n, _p in app.iter_tab_nodes(tab)]
        check(
            "opened as five nodes named after the headings",
            [n["name"] for n in nodes] == ["intro", "my_notes", "todo", "setext_title", "my_notes_2"],
        )
        kinds = {b[0] for n in nodes for b in n["blocks"]}
        check("lines become Markdown blocks", {"heading", "checkbox", "bullet", "numbered", "quote", "link", "rule", "blank"} <= kinds)
        code = portable.strip_portable(app.generate_code_for_tab(tab, "markdown"))
        check("the generated document is the original, line breaks and tabs included", code.strip("\n") == DOC.strip("\n"))

        doc = (
            "# Markers\n\nThey look like this:\n\n```python\n# $$$blockliner:node:ask$$$ start\nage = 1\n"
            "# $$$blockliner:node:ask$$$ end\n```\n\nText after the example.\n"
        )
        app.open_text_as_nodes(doc)
        app.update()
        tab = app.tabs[app.active_tab_index]
        out = portable.strip_portable(app.generate_code_for_tab(tab, "markdown"), app.get_comment_token("markdown"))
        check("a document showing marker lines as examples opens whole", out.strip("\n") == doc.strip("\n"))
        check("and as one node", len([n for n, _p in app.iter_tab_nodes(tab)]) == 1)

        with app._language_scope("text"):
            blocks, _m, _r = app.import_code_to_blocks("first\n\nsecond\n")
        check("plain text keeps its blank line", [b[0] for b in blocks].count("blank") == 1)
        with app._language_scope("python"):
            blocks, _m, _r = app.import_code_to_blocks("x = 1\n\ny = 2\n")
        check("code still drops blank lines", len(blocks) == 2)
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
