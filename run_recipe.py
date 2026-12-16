# Blockliner: run_recipe.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""How a language is run: the "run" recipe in a language pack's manifest.json (pure, no Tk).

    "run": {
      "filename": "blockliner_script.{ext}",            optional; {class} is the code's first class name (Java)
      "setting": "cpp_compiler",                        optional: the Settings key whose value is tried first for step 1
      "install": "Install g++ (Fedora: sudo dnf install gcc-c++).",
      "steps": [
        {"tools": [["g++"], ["clang++"]], "argv": ["{tool}", "{file}", "-o", "{exe}"], "label": "Compiling"},
        {"tools": [["{exe}"]], "argv": ["{tool}"], "start": true}
      ]
    }

Each step names the programs it may use (the first one that exists is taken, so `python3`, `python` and `py` all work)
and the command line, where an element that is exactly "{tool}" becomes the chosen program (with its own arguments)
and the other elements can use {file}, {exe}, {dir}, {name} and {class}. Steps run in order and must succeed; the step
marked "start" is the program itself and runs in a terminal. A language without a recipe can't be run from here.
"""

import os
import re
import shlex
import shutil

_CLASS = re.compile(r"\bclass\s+([A-Za-z_]\w*)")
_FIELDS = re.compile(r"\{(tool|file|exe|dir|name|class|ext)\}")


def class_name(code, default="Main"):
    m = _CLASS.search(code or "")
    return m.group(1) if m else default


def clean(recipe):
    """The recipe if it is well formed, else None (a bad one is ignored, never fatal)."""
    if not isinstance(recipe, dict) or not isinstance(recipe.get("steps"), list) or not recipe["steps"]:
        return None
    for step in recipe["steps"]:
        if not isinstance(step, dict):
            return None
        tools, argv = step.get("tools"), step.get("argv")
        if (
            not isinstance(tools, list)
            or not tools
            or not all(isinstance(t, list) and t and all(isinstance(x, str) for x in t) for t in tools)
        ):
            return None
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
            return None
    return recipe


def _exists(parts, which):
    return bool(which(parts[0]) or os.path.isfile(parts[0]))


def find_tool(candidates, which=shutil.which, preferred=None):
    """The first candidate (an argument list) that exists, or None. `preferred` is a command line typed in Settings."""
    options = []
    if preferred and preferred.strip():
        try:
            options.append(shlex.split(preferred, posix=(os.name != "nt")))
        except ValueError:
            options.append([preferred.strip()])
    options.extend(candidates)
    for parts in options:
        if parts and _exists(parts, which):
            return parts
    return None


def expand(argv, values, tool):
    out = []
    for element in argv:
        if element == "{tool}":
            out.extend(tool)
        else:
            out.append(_FIELDS.sub(lambda m: str(values.get(m.group(1), "")), element))
    return out


class Plan:
    def __init__(self):
        self.filename = None
        self.steps = []  # [(argv, label, start)]
        self.missing = None  # a message when a program wasn't found


def plan(recipe, code, folder, ext, preferred=None, which=shutil.which):
    """The files and commands to run `code`. Returns a Plan; `missing` says what to install when a program isn't found."""
    p = Plan()
    values = {"dir": folder, "ext": ext.lstrip("."), "class": class_name(code)}
    p.filename = _FIELDS.sub(lambda m: str(values.get(m.group(1), "")), recipe.get("filename") or "blockliner_script.{ext}")
    values["file"] = os.path.join(folder, p.filename)
    values["name"] = os.path.splitext(p.filename)[0]
    values["exe"] = os.path.join(folder, "blockliner_program" + (".exe" if os.name == "nt" else ""))
    for i, step in enumerate(recipe["steps"]):
        candidates = [expand(t, values, []) for t in step["tools"]]
        # the program a compile step is about to build can't be looked for yet
        tool = ([candidates[0]] if candidates[0][0] == values["exe"] else [None])[0] or find_tool(
            candidates, which, preferred if i == 0 else None
        )
        if tool is None:
            tried = ", ".join(c[0] for c in candidates)
            p.missing = f"Couldn't find {tried} on this computer." + (" " + recipe["install"] if recipe.get("install") else "")
            return p
        p.steps.append((expand(step["argv"], values, tool), step.get("label") or "", bool(step.get("start"))))
    return p


def describe(recipe, filename):
    """The same thing as one line a person could type (for Export & Run), using each step's first program."""
    values = {
        "dir": ".",
        "file": filename,
        "name": os.path.splitext(filename)[0],
        "exe": "./output",
        "class": os.path.splitext(filename)[0],
        "ext": os.path.splitext(filename)[1].lstrip("."),
    }
    return " && ".join(" ".join(expand(s["argv"], values, expand(s["tools"][0], values, []))) for s in recipe["steps"])
