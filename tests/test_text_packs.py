# Blockliner: tests/test_text_packs.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The Markdown and Text packs: they load as kind 'text', make the text their blocks say, open by file ending, and
the dropdown groups them under 'Text and data'. Run under Xvfb."""

import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import loader

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def fill(template, params):
    out = template
    for k, v in params.items():
        out = out.replace(f"[[{k}]]", v)
    return out


def pure():
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "languages")
    for lang in ("markdown", "text"):
        manifest, blocks = loader.load_language_pack(os.path.join(root, lang))
        check(f"{lang} loads and is kind text", manifest["kind"] == "text" and len(blocks) >= 6)
        check(f"{lang} has no run recipe and comments close", "run" not in manifest and manifest["comment_token"] == ["<!--", "-->"])
        check(f"{lang} has an escape-hatch block", "raw_code" in blocks)
        for bid, b in blocks.items():
            names = {p["name"] for p in b["params"]}
            used = set(re.findall(r"\[\[(\w+)\]\]", b["template"]))  # the engine's own slot syntax: [[[text]]] is [ + [[text]] + ]
            check(f"{lang}/{bid}: every [[slot]] is a parameter", used <= names)
    manifest, blocks = loader.load_language_pack(os.path.join(root, "markdown"))
    d = lambda bid: {p["name"]: p["default"] for p in blocks[bid]["params"]}
    check("heading writes # Title", fill(blocks["heading"]["template"], d("heading")) == "# Title\n")
    check("link writes [a link](https://example.com)", fill(blocks["link"]["template"], d("link")) == "[a link](https://example.com)\n")
    check("image writes ![description](picture.png)", fill(blocks["image"]["template"], d("image")) == "![description](picture.png)\n")
    check("task writes - [ ] task", fill(blocks["checkbox"]["template"], d("checkbox")) == "- [ ] task\n")


def window():
    try:
        from ui import BlocklinerUI
        from ui_common import LANGUAGE_EXTENSIONS
    except ImportError:
        return
    check("file endings map", LANGUAGE_EXTENSIONS.get(".md") == "markdown" and LANGUAGE_EXTENSIONS.get(".txt") == "text")
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    try:
        for _ in range(4):
            app.update()
        values = list(app.language_dropdown_values())
        check(
            "the dropdown has a Text and data section with both",
            "markdown" in values and "text" in values and any("Text and data" in v for v in values),
        )
        app.lang_var.set("markdown")
        app.on_language_change()
        for _ in range(4):
            app.update()
        check("switching to markdown loads its blocks", "heading" in app.blocks and "paragraph" in app.blocks)
        tab = app.tabs[app.active_tab_index]
        app.get_active_node(tab)["blocks"][:] = [("heading", {"level": "##", "text": "Hello"}), ("bullet", {"text": "one"})]
        app.refresh_workspace()
        app.update_generated_code()
        code = app.generate_code_for_tab(tab, "markdown")
        check("the blocks make Markdown", "## Hello\n- one" in code)
        import portable

        start, end = portable.node_marker_lines("abc", app.get_comment_token("markdown"))
        check(
            "node markers are HTML comments (invisible when rendered)",
            start.startswith("<!-- $$$blockliner:node:abc") and start.endswith("-->"),
        )
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
