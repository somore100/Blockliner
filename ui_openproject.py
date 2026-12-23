# Blockliner: ui_openproject.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""File > Import Folder...: pick a folder, scan it, and show the Import files window (ui_importfiles) with what it holds,
so the nodes each file would become can be looked at and changed before anything is made. See project_scan."""

import os

import portable
import project_scan
import ui_filepicker as filedialog
from ui_common import LANGUAGE_EXTENSIONS


class OpenProjectMixin:
    def open_project_dialog(self, folder=None):
        """Ask for a folder (unless given), scan it, show the Import files window for it."""
        if folder is None:
            folder = filedialog.askdirectory(title="Import folder - pick the project's root folder")
        if not folder:
            return None
        entries, truncated = project_scan.scan_folder(folder, LANGUAGE_EXTENSIONS)
        entries = [e for e in entries if e["ok"] or e["language"]]  # files of no known type are not worth a row
        name = os.path.basename(os.path.abspath(folder)) or folder
        note = f"Only the first {project_scan.MAX_FILES} files of the folder were looked at." if truncated else ""
        return self.open_import_files_dialog(entries, title=f"Import folder - {name}", note=note)

    def import_project_file(self, entry, split):
        """Import one scanned entry as a new file tab, at once, with no preview (used by Open with and by following a
        folder). split=True: nodes by top-level code (portable.split_top_level); False: the whole file as one node.
        Returns diagnostics or None."""
        if not entry.get("ok"):
            return None
        lang = entry["language"]
        if not os.path.isdir(os.path.join(self.languages_path, lang)):
            return None
        try:
            text = project_scan.read_text(entry["path"])
        except OSError:
            return None
        token = self.get_comment_token(lang) or "#"
        chunks = portable.split_for_language(text, lang) if split else []
        if not chunks:
            stem = os.path.splitext(os.path.basename(entry["rel"]))[0]
            chunks = [(stem or "main", text)]
        marked = portable.wrap_with_markers(chunks, token)
        return self.load_portable_text(marked, title=project_scan.node_title(entry["rel"]), language=lang)

    def import_project_files(self, entries, split):
        """Import several at once; ends on the Files layer. Returns how many opened."""
        done = 0
        for e in entries:
            if self.import_project_file(e, split) is not None:
                done += 1
        if done:
            self.goto_layer("files")
        return done
