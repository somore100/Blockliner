# Blockliner: applog.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A small log file for things that go wrong (pure, no Tk): <data folder>/logs/blockliner.log, 3 x 200 KB, rotated.

Packaged builds have no console, so errors in timers, callbacks and threads used to vanish. `setup()` is called once at
start; after that `warn()` and `error()` write to the file (and still to stderr), and uncaught exceptions - on the main
thread, in worker threads and in Tk callbacks - are recorded with their traceback."""

import logging
import logging.handlers
import os
import sys
import threading
import traceback

import app_paths

_NAME = "blockliner"
_installed = False


def log_file():
    return os.path.join(app_paths.data_root(), "logs", "blockliner.log")


def setup():
    """Create the log file's handler (once) and hook uncaught exceptions. Never raises: no log is better than no app."""
    global _installed
    logger = logging.getLogger(_NAME)
    if _installed:
        return logger
    _installed = True
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        path = log_file()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(path, maxBytes=200_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
    except OSError:
        pass
    _hook_exceptions()
    return logger


def _hook_exceptions():
    previous = sys.excepthook

    def on_main(kind, value, tb):
        error("uncaught exception", (kind, value, tb))
        previous(kind, value, tb)

    sys.excepthook = on_main
    previous_thread = threading.excepthook

    def on_thread(args):
        error(f"uncaught exception in thread {getattr(args.thread, 'name', '?')}", (args.exc_type, args.exc_value, args.exc_traceback))
        previous_thread(args)

    threading.excepthook = on_thread


def warn(message):
    logging.getLogger(_NAME).warning(message)
    print(message, file=sys.stderr)


def error(where, exc_info=None):
    """Record `where` with the traceback of exc_info (a (type, value, tb) tuple, or None for the current exception)."""
    info = exc_info or sys.exc_info()
    text = "".join(traceback.format_exception(*info)) if info and info[0] else ""
    logging.getLogger(_NAME).error(f"{where}\n{text}".rstrip())
