# Blockliner: requirements.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A project's list of packages it needs (pure, no Tk).

Kept per project (all its files together), one pip requirement per entry: `requests`, `numpy>=1.24`.
Only plain names with an optional [extras] and version limits are accepted, never options, paths or URLs,
so nothing in the list can change how pip is run.
"""

import ast
import re

import dep_install

_ONE = r"[<>=!~]=?[A-Za-z0-9.*+!_-]+"
SPEC = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}(\[[A-Za-z0-9,_-]+\])?(" + _ONE + r"(," + _ONE + r")*)?$")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")
MAX_ENTRIES = 200


def _tidy(text):
    """One entry with the spaces around version operators removed; any other space leaves it invalid."""
    return re.sub(r"\s*([<>=!~,]+)\s*", r"\1", (text or "").strip())


def package_name(spec):
    m = _NAME.match(spec or "")
    return m.group(0) if m else ""


def _key(spec):
    return re.sub(r"[-_.]+", "-", package_name(spec)).lower()


def clean(items):
    """The valid entries of `items`, trimmed, without duplicates (the first of a package wins), in order."""
    out, seen = [], set()
    for item in items if isinstance(items, (list, tuple)) else []:
        if not isinstance(item, str):
            continue
        spec = _tidy(item)
        if SPEC.match(spec) and _key(spec) not in seen and len(out) < MAX_ENTRIES:
            seen.add(_key(spec))
            out.append(spec)
    return out


def parse_text(text):
    """(entries, rejected lines) from text with one requirement per line; # starts a comment."""
    lines = [ln.split("#", 1)[0].strip() for ln in (text or "").splitlines()]
    lines = [ln for ln in lines if ln]
    good = clean(lines)
    return good, [ln for ln in lines if not SPEC.match(_tidy(ln))]


def to_text(items):
    """requirements.txt text."""
    return "".join(s + "\n" for s in clean(items))


def merge(items, more):
    return clean(list(items or []) + list(more or []))


def imported_modules(code):
    """Top-level module names a Python source imports (absolute imports only). {} when it doesn't parse."""
    try:
        tree = ast.parse(code or "")
    except (SyntaxError, ValueError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


def detect(codes, own_modules=()):
    """Packages the given sources import that pip could supply: not the standard library and not the project's own
    files (`own_modules`, module names). Sorted."""
    own = set(own_modules)
    mods = set()
    for code in codes:
        mods |= imported_modules(code)
    out = set()
    for module in mods:
        if module in own or module in dep_install.STDLIB or module == "__future__":
            continue
        package, _why = dep_install.package_for(module)
        if package:
            out.add(package)
    return sorted(out, key=str.lower)
