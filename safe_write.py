# Blockliner: safe_write.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Writing a file so a crash or a full disk can never leave half of it (pure, no Tk)."""

import os
import shutil
import tempfile


def _default_mode():
    """What open() would give a new file: 0666 minus the umask."""
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask


def write_text_atomic(path, text, keep_backup=False, new_mode=None):
    """Write text (UTF-8) to path: first into a temporary file next to it, then swap it in
    in one step. The old file is untouched until the new one is complete. With keep_backup the
    previous version stays beside it as '<name>.bak' (one generation). An existing file keeps its permissions
    (an executable script stays executable); a new file gets `new_mode`, by default what open() would give it."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if keep_backup and os.path.isfile(path):
            try:
                shutil.copy2(path, path + ".bak")
            except OSError:
                pass  # a failed backup must not stop the save
        try:
            mode = os.stat(path).st_mode & 0o7777 if os.path.exists(path) else (new_mode if new_mode is not None else _default_mode())
            os.chmod(temp, mode)
        except OSError:
            pass  # permissions are best effort (some shares refuse chmod)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise
