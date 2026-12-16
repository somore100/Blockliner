# Blockliner: project_needs.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What a project needs besides Blockliner itself (pure, no Tk). See docs/external-tools.md section 7.

Most projects need nothing: languages, blocks and a run command cover them. A project that only works with a certain
extension (for example one that reads a file format), or later with an engine, lists it:

    "needs": [{"kind": "extension", "id": "someone/sb3-decoder", "hint": "https://..."}]

The list is saved in the project file, never in the source code. When a project is opened, what is missing is listed
with its hint. Nothing is ever installed or switched on by this: a list that came inside a project file is only text.
Engines are not built yet, so an engine need is always reported as not available.
"""

import re

KINDS = (("extension", "Extension"), ("engine", "Engine"))
MAX_NEEDS = 50
MAX_HINT = 300
_EXTENSION_ID = re.compile(r"^[a-z0-9_-]+/[a-z0-9_-]+$")  # the same shape extensions.py accepts
_ENGINE_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,79}$")

STATUS_TEXT = {
    "ok": "installed and on",
    "off": "installed, switched off (Tools > Extensions...)",
    "missing": "not installed",
    "unsupported": "engines are not built into this Blockliner yet",
}


def id_problem(kind, ident):
    """Why an id can't be used ("" when fine)."""
    ident = (ident or "").strip()
    if kind == "extension" and not _EXTENSION_ID.match(ident):
        return "An extension id looks like author/name (lowercase letters, digits, - and _)."
    if kind == "engine" and not _ENGINE_ID.match(ident):
        return "An engine id is lowercase letters, digits, . - and _ (for example blender-cli)."
    if kind not in dict(KINDS):
        return "Choose Extension or Engine."
    return ""


def clean(items):
    """The needs list with every entry checked: [{"kind", "id", "hint"}], duplicates and broken entries left out."""
    out, seen = [], set()
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kind, ident, hint = item.get("kind"), item.get("id"), item.get("hint", "")
        if not isinstance(ident, str) or not isinstance(hint, str) or id_problem(kind, ident):
            continue
        ident = ident.strip()
        if (kind, ident) in seen:
            continue
        seen.add((kind, ident))
        out.append({"kind": kind, "id": ident, "hint": " ".join(hint.split())[:MAX_HINT]})
        if len(out) >= MAX_NEEDS:
            break
    return out


def status(need, installed, enabled):
    """ok / off / missing / unsupported for one need, given the installed and the switched-on extension ids."""
    if need["kind"] == "engine":
        return "unsupported"
    if need["id"] in enabled:
        return "ok"
    return "off" if need["id"] in installed else "missing"


def unmet(needs, installed, enabled):
    """[(need, status)] for the needs that are not met, in list order."""
    return [(n, s) for n in clean(needs) for s in [status(n, installed, enabled)] if s != "ok"]


def describe(need, state=None):
    kind = dict(KINDS).get(need["kind"], need["kind"])
    text = f"{kind} {need['id']}"
    if state:
        text += f": {STATUS_TEXT.get(state, state)}"
    if need.get("hint"):
        text += f"\n    {need['hint']}"
    return text


def open_message(missing):
    """The note shown when a project with unmet needs is opened ("" when nothing is missing)."""
    if not missing:
        return ""
    lines = [describe(n, s) for n, s in missing]
    return (
        "This project says it needs:\n\n"
        + "\n".join(lines)
        + "\n\nBlockliner installs nothing by itself. Get what you trust from where the hint says, then turn it on in "
        "Tools > Extensions... The list is in Tools > Project Needs..."
    )
