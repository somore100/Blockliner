# Blockliner: project_undo.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Project-wide undo (pure, no Tk): whole-project snapshots, not per-keystroke.

The app records a snapshot before a change that should be undoable (an
extension's edit, a code-to-blocks sync). Undo swaps the project back to the
last snapshot and keeps the state it replaced for redo. Snapshots are deep
copies, so they never change afterwards. `limit` keeps memory in check.
"""

import copy

DEFAULT_LIMIT = 20


class UndoStack:
    def __init__(self, limit=DEFAULT_LIMIT):
        self.limit = limit
        self._undo, self._redo = [], []  # [(label, state)]

    def record(self, label, state):
        """Remember `state` (what the project looks like BEFORE the change)."""
        self._undo.append((label, copy.deepcopy(state)))
        del self._undo[: -self.limit]
        self._redo.clear()

    def drop_last(self):
        """Forget the step just recorded (the change it was for did not happen)."""
        if self._undo:
            self._undo.pop()

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo_label(self):
        return self._undo[-1][0] if self._undo else ""

    def redo_label(self):
        return self._redo[-1][0] if self._redo else ""

    def undo(self, current_state):
        """(label, state to restore) or None; `current_state` is kept for redo."""
        if not self._undo:
            return None
        label, state = self._undo.pop()
        self._redo.append((label, copy.deepcopy(current_state)))
        return label, state

    def redo(self, current_state):
        if not self._redo:
            return None
        label, state = self._redo.pop()
        self._undo.append((label, copy.deepcopy(current_state)))
        return label, state

    def clear(self):
        self._undo.clear()
        self._redo.clear()


def files_state(files, active_index):
    """A snapshot of a workspace's files."""
    return {"files": copy.deepcopy(files), "active_index": active_index}


def restore_files(files, state):
    """Put a snapshot back into the live `files` list (in place) and return its
    active index. The snapshot stays usable (it is copied again)."""
    files[:] = copy.deepcopy(state["files"])
    return state["active_index"] if 0 <= state["active_index"] < len(files) else 0


# What a followed tab remembers about its file on disk. It is NOT part of the project's content: an undo must bring the
# blocks back but leave this as it is now, so the write-back sees "the file has the newer text" and writes the older one.
FOLLOW_KEYS = ("follow_state", "follow_job", "follow_pending", "follow_notice_at", "follow_renames")


def carry_follow_state(live_tabs, files):
    """After `files` was replaced by a snapshot: give each followed tab the live tab's disk bookkeeping (matched by the
    file it follows). Returns the restored followed tabs whose nodes differ from the live ones (they need writing)."""
    live = {t.get("followed"): t for t in live_tabs if t.get("followed") is not None}
    changed = []
    for tab in files:
        rel = tab.get("followed")
        src = live.get(rel) if rel is not None else None
        for key in FOLLOW_KEYS:
            if src is not None and key in src:
                tab[key] = src[key]
            else:
                tab.pop(key, None)
        if src is not None and tab.get("nodes") != src.get("nodes"):
            changed.append(tab)
    return changed
