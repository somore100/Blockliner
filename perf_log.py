# Blockliner: perf_log.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Timings in the terminal, for finding what is slow (pure: needs only the Tk object handed to it). Off unless the
setting "Print timings in the terminal" is on or BLOCKLINER_TIMING=1 is set.

Each line is how long one step took until it was drawn. A watchdog also notices when the window stops answering and
prints where the program is at that moment."""

import faulthandler
import os
import sys
import threading
import time

STALL_SECONDS = 3.0
BEAT_MS = 250
# the app's methods worth timing: looked up by name, so a missing one is simply skipped
TIMED = ("load_blocks_for_language", "on_language_change", "refresh_palette", "refresh_workspace", "update_generated_code",
         "load_portable_text", "apply_zoom", "toggle_ui_boxes")  # fmt: skip

on = bool(os.environ.get("BLOCKLINER_TIMING"))


def say(text):
    if sys.stderr is not None:  # a windowed build on Windows has none
        print(f"[timing] {text}", file=sys.stderr, flush=True)


LAYERS = {"files": "Files", "file": "Nodes", "node": "Blocks"}  # view_mode -> the name on its button


def report(app, name, started):
    """Print `name`, with the layer on screen, once what it drew is there (idle callbacks run after the pending redraws)."""
    layer = LAYERS.get(getattr(app, "view_mode", None))
    where = f" ({layer} view)" if layer else ""
    app.after_idle(lambda: say(f"{name}{where}: {(time.perf_counter() - started) * 1000:.0f} ms"))


def _wrap(app, name, method):
    def timed(*args, **kwargs):
        if not on:
            return method(*args, **kwargs)
        started = time.perf_counter()
        try:
            return method(*args, **kwargs)
        finally:
            report(app, name, started)

    return timed


class Watchdog:
    """The window's timer marks a heartbeat; a helper thread prints the stack when it stops."""

    def __init__(self, app, stall=STALL_SECONDS):
        self.app, self.stall = app, stall
        self.beat = time.monotonic()
        self.stalled = None  # when the reported stall began
        self.stop = threading.Event()
        self._tick()
        threading.Thread(target=self._watch, daemon=True).start()

    def _tick(self):
        self.beat = time.monotonic()
        self.app.after(BEAT_MS, self._tick)

    def check(self, now):
        if self.stalled is None and now - self.beat > self.stall:
            self.stalled = self.beat
            say(f"the window has not answered for {now - self.beat:.0f} s; this is where the program is:")
            try:
                faulthandler.dump_traceback(file=sys.stderr, all_threads=True)
            except (AttributeError, ValueError, OSError):
                pass
        elif self.stalled is not None and self.beat > self.stalled:
            say(f"answering again after {self.beat - self.stalled:.1f} s")
            self.stalled = None

    def _watch(self):
        while not self.stop.wait(0.5):
            self.check(time.monotonic())


def install(app):
    """Time the app's main steps and start the watchdog. Safe to call again (turning the setting on in a running app)."""
    if getattr(app, "_perf_watchdog", None) is not None:
        return
    for name in TIMED:
        method = getattr(app, name, None)
        if method is not None:
            setattr(app, name, _wrap(app, name, method))
    app._perf_watchdog = Watchdog(app)
