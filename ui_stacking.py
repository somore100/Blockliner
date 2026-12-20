# Blockliner: ui_stacking.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""New windows open on top of the window they were opened from.

Every dialog is made a child of the main window, so the window manager is free to stack two of them either way: About
opened from Settings could end up underneath it. When a window first appears, it is tied to the window that has the input
grab or the keyboard at that moment, and so stays above it. One place for all windows, message boxes included."""

import tkinter as tk


def install(app):
    app._seen_windows = []  # paths, oldest first
    for tag in ("Toplevel", "Dialog"):  # "Dialog" is Tk's own message box
        app.bind_class(tag, "<Map>", lambda e: _mapped(app, str(e.widget)), add="+")
        app.bind_class(tag, "<Destroy>", lambda e: _gone(app, str(e.widget)), add="+")


def bring_forward(app, win):
    """For a window that is already open and is asked for again (it may be under a dialog opened since)."""
    _stack(app, str(win), app._seen_windows)
    win.focus_force()


def _gone(app, path):
    if path in app._seen_windows:
        app._seen_windows.remove(path)


def _mapped(app, path):
    if path in app._seen_windows:  # shown again after minimizing: leave the order alone
        return
    try:
        if int(app.tk.call("wm", "overrideredirect", path) or 0):  # tooltips, drag ghosts, drop-down lists
            return
        # a message box has grabbed the input itself by now, so it also looks at what was opened before it
        older = app._seen_windows if app.tk.call("winfo", "class", path) == "Dialog" else []
        _stack(app, path, older)
    except tk.TclError:
        return
    app._seen_windows.append(path)


def _usable(app, other, win):
    return bool(
        other
        and other not in (".", win)
        and int(app.tk.call("winfo", "exists", other))
        and int(app.tk.call("winfo", "ismapped", other))
        and not int(app.tk.call("wm", "overrideredirect", other) or 0)
    )


def _owner(app, win, older):
    """The dialog the user is working in: the one holding the input, else the one with the keyboard."""
    for found in (str(app.tk.call("grab", "current", ".")), str(app.tk.call("focus"))):
        if found and int(app.tk.call("winfo", "exists", found)):
            found = str(app.tk.call("winfo", "toplevel", found))
            if _usable(app, found, win):
                return found
    return next((other for other in reversed(older) if _usable(app, other, win)), None)


def _stack(app, win, older):
    owner = _owner(app, win, older)
    if owner is not None:
        # The owner may be tied to this window (opened while it had the keyboard): undo that, or the two would be each
        # other's child, which Tk refuses
        below, above = owner, str(app.tk.call("wm", "transient", owner))
        while above and above != win:
            below, above = above, str(app.tk.call("wm", "transient", above))
        if above == win:
            app.tk.call("wm", "transient", below, str(app.tk.call("wm", "transient", win)) or ".")
        app.tk.call("wm", "transient", win, owner)
    app.tk.call("raise", win)
