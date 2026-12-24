# Blockliner: project_files.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Which files make up "Run Whole Project" (pure, no Tk).

The Python files (tabs) of the open project are written side by side in one temp folder under
their own names, so `import helper` works between them, and the file you are looking at is the
one that starts. A followed file keeps its path inside the followed folder.
"""

import re

_BAD = re.compile(r"[^A-Za-z0-9_.\-]+")


def file_name(title):
    """A file name for a tab title: no spaces or odd characters, always ends in .py."""
    name = str(title or "").replace("●", "").strip()
    if name.endswith(" (missing)"):
        name = name[: -len(" (missing)")]
    name = _BAD.sub("_", name).strip("._") or "untitled"
    return name if name.endswith(".py") else name + ".py"


def _safe_rel(rel):
    """A followed file's relative path if it stays inside the folder, else None."""
    parts = str(rel or "").replace("\\", "/").split("/")
    if not parts or any(p in ("", ".", "..") for p in parts) or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        return None
    return "/".join(parts)


def plan(tabs, active_index):
    """(files, entry, notes) for tabs = [{"title", "followed", "language", "code"}].
    files = {relative path: code}; entry = the path to start, or None when there is nothing to run."""
    files, entry, notes, _chosen = plan_with_tabs(tabs, active_index)
    return files, entry, notes


def plan_with_tabs(tabs, active_index):
    """plan() and, as a fourth value, {relative path: index in `tabs`} (which tab each file was made from)."""
    files, entry, notes, chosen = {}, None, [], {}
    for index, tab in enumerate(tabs):
        code = (tab.get("code") or "").strip()
        if tab.get("language") != "python":
            continue
        if not code or code.startswith("# No code"):
            notes.append(f"'{tab.get('title')}' has no code and was left out.")
            continue
        name = _safe_rel(tab.get("followed")) if tab.get("followed") else None
        name = name or file_name(tab.get("title"))
        base, n = name, 2
        while name in files:
            stem = base[:-3]
            name = f"{stem}_{n}.py"
            n += 1
        files[name] = tab["code"]
        chosen[index] = name
    if files:
        entry = chosen.get(active_index) or next(iter(files))
        if active_index not in chosen:
            notes.append(
                f"The open file can't run ({'not Python' if (tabs[active_index].get('language') != 'python') else 'no code'}), "
                f"so '{entry}' starts."
            )
    return files, entry, notes, {name: index for index, name in chosen.items()}
