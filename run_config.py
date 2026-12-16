# Blockliner: run_config.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A project's own run command (pure, no Tk).

"Run in Blockliner" starts a generated Python file with Blockliner's own Python. Many projects start differently:
`source venv/bin/activate && python gui.py`, `venv/bin/python main.py --debug`, `npm start`. This module holds what
the project needs for that: the command and an optional working folder (saved in the project file), the choice of
where it runs, an approval step (a command that came with a project file you opened is never run until you say so
on this machine), and the shell command line that starts it.

Where the command runs:
  * a followed folder: in that folder, on the real files;
  * a folder named in the project's settings: there, as it is (Blockliner writes nothing into it);
  * otherwise: in a fresh temporary folder holding the project's generated files side by side, with
    BLOCKLINER_PROJECT_DIR pointing at the folder the project file is saved in (for a venv, assets, ...).
"""

import hashlib
import os
import re

import project_files

MAX_COMMAND = 2000
MAX_FOLDER = 500
MAX_APPROVED = 200
_BAD = re.compile(r"[\x00\r\n]")


def clean(config):
    """{"command", "folder"} with both trimmed, or {} when there is no usable command."""
    if not isinstance(config, dict):
        return {}
    command, folder = config.get("command"), config.get("folder", "")
    if not isinstance(command, str) or not isinstance(folder, str):
        return {}
    command, folder = command.strip(), folder.strip()
    if not command or _BAD.search(command) or _BAD.search(folder) or len(command) > MAX_COMMAND or len(folder) > MAX_FOLDER:
        return {}
    return {"command": command, "folder": folder}


def problem(command, folder=""):
    """Why a typed command or folder can't be saved, or "" when it is fine."""
    command, folder = (command or "").strip(), (folder or "").strip()
    if not command:
        return "Type the command that starts the project."
    if _BAD.search(command) or _BAD.search(folder):
        return "The command and the folder must each be one line."
    if len(command) > MAX_COMMAND:
        return f"The command is too long (limit {MAX_COMMAND} characters)."
    if len(folder) > MAX_FOLDER:
        return f"The folder is too long (limit {MAX_FOLDER} characters)."
    return ""


def fingerprint(config):
    """What an approval is for: the exact command and folder."""
    config = clean(config)
    return hashlib.sha256(f"{config.get('command', '')}\0{config.get('folder', '')}".encode("utf-8")).hexdigest()[:32] if config else ""


def is_approved(approved, config):
    return bool(fingerprint(config)) and fingerprint(config) in (approved if isinstance(approved, list) else [])


def approve(approved, config):
    """The approval list with this command added (newest last, bounded)."""
    out = [x for x in (approved if isinstance(approved, list) else []) if isinstance(x, str)]
    key = fingerprint(config)
    if key and key not in out:
        out.append(key)
    return out[-MAX_APPROVED:]


def shell_argv(command, os_name=None, which=None):
    """The program and arguments that run `command` through the system shell (bash when there is one, so
    `source venv/bin/activate` works; cmd on Windows)."""
    os_name = os_name or os.name
    if os_name == "nt":
        return ["cmd", "/d", "/s", "/c", command]
    import shutil

    which = which or shutil.which
    shell = which("bash") or "/bin/sh"
    return [shell, "-c", command]


def environment(base, project_dir, run_dir):
    """The environment a command starts with: yours, plus unbuffered UTF-8 Python output and where things are."""
    env = dict(base)
    env.update(
        {
            "PYTHONUNBUFFERED": "1",
            "PYTHONIOENCODING": "utf-8",
            "BLOCKLINER_PROJECT_DIR": project_dir or "",
            "BLOCKLINER_RUN_DIR": run_dir or "",
        }
    )
    return env


def named_folder(config, project_dir):
    """The working folder typed in the settings, made absolute (a relative one counts from the project's own folder,
    `~` is your home folder), or None when it is left empty."""
    folder = clean(config).get("folder", "")
    if not folder:
        return None
    folder = os.path.expanduser(folder)
    if not os.path.isabs(folder) and project_dir:
        folder = os.path.join(project_dir, folder)
    return os.path.abspath(folder)


def plan_files(tabs, ext_for):
    """{relative path: code} for the temporary run folder. tabs = [{"title", "followed", "language", "code"}];
    ext_for(language) gives the file ending. Files without code are left out; a followed file keeps its own path."""
    files = {}
    for tab in tabs:
        code = tab.get("code") or ""
        if not code.strip() or code.startswith("# No code"):
            continue
        name = project_files._safe_rel(tab.get("followed")) if tab.get("followed") else None
        if not name:
            ext = ext_for(tab.get("language")) or ".txt"
            stem = project_files.file_name(tab.get("title"))[:-3]
            name = stem if stem.lower().endswith(ext.lower()) else stem + ext  # a title that already ends in .js
        base, n = name, 2
        while name in files:
            stem, ext = os.path.splitext(base)
            name = f"{stem}_{n}{ext}"
            n += 1
        files[name] = code
    return files


def summary(config):
    """One line for menus and the run window title."""
    config = clean(config)
    return config.get("command", "")[:60] + ("..." if len(config.get("command", "")) > 60 else "")
