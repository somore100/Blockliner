# Blockliner: language_scaffold.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Starting files for a new language pack (pure, no Tk). A pack is a folder with
manifest.json and blocks/*.json; the loader skips a folder without a manifest."""

import json
import os
import re
import shlex

NAME_RE = re.compile(r"[a-z][a-z0-9_]{0,31}")

RAW_CODE_BLOCK = {
    "display_name": "Raw Code",
    "category": "Advanced",
    "description": "Write code in this language directly.",
    "template": "[[code]]\n",
    "params": [{"name": "code", "type": "expression", "default": ""}],
}


def name_problem(name):
    """Why a language name can't be used (empty string when it is fine)."""
    if not name:
        return "The language name can't be empty."
    if not NAME_RE.fullmatch(name):
        return "Use lowercase letters, digits and _ only, starting with a letter (e.g. lua)."
    return ""


ENDING_RE = re.compile(r"\.?[A-Za-z0-9_+\-]{1,12}")


def run_problem(command, ending=""):
    """Why a typed run command or file ending can't be used ("" when fine, also when both are empty)."""
    command, ending = (command or "").strip(), (ending or "").strip()
    if not command:
        return "Type the run command too, or leave both empty." if ending else ""
    if "\n" in command or "\r" in command:
        return "The run command must be one line."
    try:
        parts = shlex.split(command)
    except ValueError as e:
        return f"The run command can't be read: {e}."
    if not parts or parts[0] in ("{file}", "{tool}"):
        return "Start the run command with the program, for example: php {file}"
    if ending and not ENDING_RE.fullmatch(ending):
        return "The file ending is letters and digits, like .php"
    return ""


def run_recipe_from(command, ending="", install=""):
    """A manifest "run" recipe for a one-line command such as `php {file}` (the file is added at the end when the command
    does not mention it), or None when no command was typed. `ending` names the file the code is written to (.php)."""
    command = (command or "").strip()
    if not command or run_problem(command, ending):
        return None
    parts = shlex.split(command)
    if not any("{file}" in p for p in parts[1:]):
        parts.append("{file}")
    ending = (ending or "").strip()
    recipe = {
        "install": (install or "").strip() or f"Install {parts[0]} and make sure it is on your PATH.",
        "steps": [{"tools": [[parts[0]]], "argv": ["{tool}"] + parts[1:], "start": True}],
    }
    if ending:
        recipe["filename"] = "blockliner_script." + ending.lstrip(".")
    return recipe


def write_starter(languages_path, name, comment_token="#", run=None):
    """Create languages/<name>/ with a manifest and one Raw Code block, so the
    pack loads and the language is never empty. Returns the folder.
    Raises ValueError for a bad name and FileExistsError if it exists."""
    problem = name_problem(name)
    if problem:
        raise ValueError(problem)
    folder = os.path.join(languages_path, name)
    if os.path.exists(folder):
        raise FileExistsError(folder)
    blocks = os.path.join(folder, "blocks")
    os.makedirs(blocks)
    manifest = {"name": name.title(), "version": "1.0.0", "author": "You", "kind": "code", "comment_token": comment_token}
    if run:
        manifest["run"] = run
    for path, data in (
        (os.path.join(folder, "manifest.json"), manifest),
        (os.path.join(blocks, "raw_code.json"), dict(RAW_CODE_BLOCK, description=f"Write {name} code directly.")),
    ):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
    return folder
