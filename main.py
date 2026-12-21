# Blockliner: main.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""
Blockliner V2 - Entry point

Loads the master concept vocabulary + JSON language packs and starts
the visual editor UI. Unlike V1, no block code is ever imported or
exec'd - everything is JSON, loaded and schema-validated by
engine.loader before the UI ever sees it.
"""

import faulthandler
import os
import signal
import sys

import about_info
import app_paths
import data_migration
import lang_sync

# If the window ever freezes: `kill -USR1 <pid of main.py>` prints where every thread is stuck (to the terminal
# that started it), without stopping the program. Not available on Windows.
try:
    faulthandler.register(signal.SIGUSR1, all_threads=True)
except (AttributeError, ValueError, OSError, RuntimeError):
    pass

# Must run before `ui` is imported: ui_common fixes its paths at import time.
MIGRATION = data_migration.run(frozen=getattr(sys, "frozen", False))
if MIGRATION:
    print(MIGRATION[1])
elif app_paths.resolve()[1] == "fresh":
    data_migration.mark_fresh(app_paths.user_data_dir())

from ui import start_ui
from engine.loader import load_all_language_packs, load_master_concepts
from engine.renderer import with_generate_code


get_bundle_path = app_paths.bundle_dir
get_persistent_data_path = app_paths.data_root


def ensure_languages_available():
    """
    A frozen build runs its language packs from a copy of the bundled languages/ folder in the data folder, so they can
    be edited and added to. The copy is made on the first run and brought up to date on every later one (lang_sync:
    newer blocks and languages arrive, the user's own changes stay).
    """
    if not getattr(sys, "frozen", False):
        # From source the bundled languages/ is the working copy.
        return os.path.join(get_bundle_path(), "languages")
    persistent_languages = os.path.join(get_persistent_data_path(), "languages")
    bundled_languages = os.path.join(get_bundle_path(), "languages")
    backups = os.path.join(get_persistent_data_path(), "languages_backup", about_info.APP_VERSION)
    if os.path.isdir(bundled_languages):
        try:
            written, kept = lang_sync.sync(bundled_languages, persistent_languages, backups)
        except OSError as e:  # a read-only or full disk must not stop the app
            print(f"Could not update the languages in {persistent_languages}: {e}")
        else:
            if written:
                print(f"Updated {len(written)} language file(s) in {persistent_languages}")
            if kept:
                print(f"The previous versions of {len(kept)} of them are in {backups}")

    return persistent_languages


LANGUAGES_PATH = ensure_languages_available()
DEFAULT_LANGUAGE = "python"


def _tell_user(text):
    """One-time notice after a data move (or a failed attempt)."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("Blockliner data", text)
        root.destroy()
    except Exception:
        pass


def paths_to_open(args):
    """The files (or folders) Blockliner was started with: "Open with", a file dropped on the program, or typed after it."""
    return [os.path.abspath(a) for a in args if not a.startswith("-") and os.path.exists(a)]


def main():
    print("Starting Blockliner...")
    print(f"Languages folder: {LANGUAGES_PATH}")

    master_concepts = load_master_concepts(os.path.join(get_bundle_path(), "concepts.json"))
    print(f"Loaded {len(master_concepts)} universal concept(s).")

    packs = load_all_language_packs(LANGUAGES_PATH, verbose=True)
    if not packs:
        print(f"\u26a0 No language packs found under '{LANGUAGES_PATH}'.")
        print("  Check that the folder exists and contains <lang>/manifest.json + blocks/*.json.")
        blocks = {}
    else:
        print(f"Loaded {len(packs)} language pack(s): {', '.join(packs)}")
        default_pack = packs.get(DEFAULT_LANGUAGE, next(iter(packs.values())))
        blocks = with_generate_code(default_pack["blocks"])
        print(f"Active language: {DEFAULT_LANGUAGE} ({len(blocks)} block(s))")

    if MIGRATION and MIGRATION[0]:
        _tell_user(MIGRATION[1])
    start_ui(blocks, languages_path=LANGUAGES_PATH, open_paths=paths_to_open(sys.argv[1:]))


def self_check_and_exit():
    """`blockliner --self-check`: the checks of Help > Self-check without a window (a release build runs this on the
    file it just built, so a packaged build that is missing something fails before it is published)."""
    import self_check
    from ui_uinode import UI_PACKS_ROOT

    python = os.environ.get("BLOCKLINER_PYTHON", "python3")
    ctx = self_check.Context(LANGUAGES_PATH, UI_PACKS_ROOT, python)
    results = list(self_check.run_all(ctx))
    text = self_check.report(ctx, results)
    print(text)
    after = sys.argv[sys.argv.index("--self-check") + 1 :]
    if after:  # a windowed Windows build has no console: the report goes to this file as well
        with open(after[0], "w", encoding="utf-8") as f:
            f.write(text + "\n")
    sys.exit(1 if any(s == "fail" for _n, s, _d in results) else 0)


if __name__ == "__main__":
    if "--self-check" in sys.argv[1:]:
        self_check_and_exit()
    try:
        main()
    except Exception as e:
        print(f"\u2717 Blockliner failed to start: {e}", file=sys.stderr)
        sys.exit(1)
