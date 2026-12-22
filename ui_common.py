# Blockliner: ui_common.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Shared constants, theme colours, paths, default settings and small UI helpers."""

import tkinter as tk
import os
import app_paths


def darken_hex(color, factor=0.75):
    """Darken a #RRGGBB color by a factor, used for block outline shades
    that match whatever category color a custom block is assigned to."""
    try:
        color = color.lstrip("#")
        r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
        r, g, b = int(r * factor), int(g * factor), int(b * factor)
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "#000000"


def get_block_attr(block_module, name, default=None):
    """
    Read an attribute from a block. Built-in blocks (loaded from a
    language pack's per-block blocks/*.json files) and custom blocks (created via the
    visual builder) are both plain dicts, but a legacy module-style
    lookup is kept as a fallback for safety. Plain getattr() on a dict
    silently returns the default instead of the real value, and plain
    dict-style .get() on a module raises AttributeError - this
    normalizes both so call sites don't need an isinstance check every
    time (a bug that broke adding/deleting/rendering custom blocks
    entirely, since BlockWidget used module-only attribute access).
    """
    if isinstance(block_module, dict):
        return block_module.get(name, default)
    return getattr(block_module, name, default)


def safe_grab_set(window):
    """
    Grab input focus for a Toplevel dialog safely.

    grab_set() fails with 'window not viewable' if called before the
    window manager has actually mapped the window on screen. How long
    that takes varies by window manager (Cinnamon, MATE, Mutter/GNOME
    all behave slightly differently), so a fixed delay isn't reliable.

    wait_visibility() blocks (while still processing Tk events) until
    the window is confirmed visible, then grab_set() is safe to call.
    The try/except is a last-resort fallback so a window manager that
    never reports visibility can't crash the app - it just won't be
    modal in that edge case.
    """
    try:
        window.wait_visibility()
        window.grab_set()
    except tk.TclError:
        pass


from about_info import APP_VERSION, BUILD_NUMBER  # single source of truth: about_info.py  # noqa: F401 (re-exported)

# Languages available out of the box - each gets a folder with just the
# Raw Code escape-hatch block (see make_raw_code_block_source), not a
# full block set. python/cpp have their real block sets built on top of
# that same starting point; the rest are ready for you to build out.
PRESET_LANGUAGES = ["python", "cpp", "c", "csharp", "java", "javascript", "rust", "go", "html", "lucode", "markdown", "text"]

# For Load Code File's language detection
LANGUAGE_EXTENSIONS = {
    ".py": "python",
    ".pyw": "python",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".ino": "cpp",  # an Arduino sketch is C++
    ".c": "c",
    ".h": "c",
    ".cs": "csharp",
    ".js": "javascript",
    ".mjs": "javascript",
    ".java": "java",
    ".rs": "rust",
    ".go": "go",
    ".luc": "lucode",
    ".html": "html",
    ".htm": "html",
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
}

# Following a folder cuts source files into nodes; documents (Markdown, text) are not followed yet, so a README or a
# notes.txt does not turn into nodes beside your code.
FOLLOW_EXTENSIONS = {e: lang for e, lang in LANGUAGE_EXTENSIONS.items() if lang not in ("markdown", "text")}

# Dark mode color scheme
DARK_BG = "#1e1e1e"
DARK_FG = "#d4d4d4"
DARK_PANEL = "#252526"
DARK_ACCENT = "#007acc"
DARK_HOVER = "#2d2d30"
DARK_BORDER = "#3e3e42"
BLOCK_BG = "#2d2d30"
# Blocks layer renders top-level blocks in windows of this many (lazy rendering).
BLOCK_CHUNK = 60
BLOCK_HOVER = "#3e3e42"
BLOCK_SELECTED = "#094771"

# Block category colors
CATEGORY_COLORS = {
    "Basic": "#4ec9b0",
    "Math": "#ce9178",
    "Control": "#c586c0",
    "Functions": "#dcdcaa",
    "Data Structures": "#569cd6",
    "String Operations": "#9cdcfe",
    "Modules": "#4fc1ff",
    "GUI": "#b5cea8",
    "Nodes": "#ffb454",
    "Advanced": "#f48771",
    "Custom Blocks": "#ff6b9d",
}

from divider import DIVIDER_COLORS  # noqa: E402,F401  (the Divider block's colours; pure module)

_PERSISTENT_DATA_PATH = app_paths.data_root()
CUSTOM_BLOCKS_PATH = os.path.join(_PERSISTENT_DATA_PATH, "user_data", "custom_blocks.json")
BLOCKLINER_SAVES_PATH = os.path.join(_PERSISTENT_DATA_PATH, "blockliner_saves")


get_bundle_path = app_paths.bundle_dir


# Node templates: shipped ones (read-only) and the user's own (writable).
# Running from source these are the same folder.
NODES_BUNDLED_PATH = os.path.join(get_bundle_path(), "nodes")
NODES_USER_PATH = os.path.join(_PERSISTENT_DATA_PATH, "nodes")
APP_SETTINGS_PATH = os.path.join(_PERSISTENT_DATA_PATH, "user_data", "app_settings.json")

DEFAULT_SETTINGS = {
    "ai": {},  # Settings > AI (ai_settings.py); the API key is NOT here, it is in the secrets file
    "default_language": "python",
    "confirm_delete": True,
    "show_notifications": True,
    "animate_blocks": False,
    # False: the block search runs on Enter; True: on every keystroke.
    "live_search": True,
    "node_panel_open": True,
    # When you give a node a number another node already has:
    # "take" = you get it, the other node becomes unassigned (red);
    # "swap" = the other node gets your old number; "ask" = pop up a choice.
    "order_conflict": "take",
    # "smooth" = continuous wheel scrolling; "rigid" = one wheel step snaps
    # block to block (workspace layers and the palette).
    "scroll_mode": "smooth",
    # How several blocks are picked in the Blocks layer (block_split.SELECT_MODE_CHOICES):
    # "shift" = Shift+click first and last (several sections), "single" = click each,
    # "range" = click first then last.
    # The first-run tour has been seen (finished or skipped); Help > Take the tour replays it.
    "tour_done": False,
    # In the tour, go on to the next step by itself once the thing it asked you to try is done.
    "tour_auto_next": True,
    "autosave_seconds": 60,
    "block_select_mode": "shift",
    # Blocks layer zoom: "ctrl" = wheel scrolls and Ctrl+wheel zooms; "wheel" = the other way round.
    "block_zoom_wheel": "ctrl",
    # Files/Nodes canvas: print x/y numbers along the coordinate grid.
    "show_coords": False,
    # Files/Nodes canvas: when zoomed far out, draw boxes as just their
    # coloured title (no ports, ids, buttons) like ComfyUI does.
    "lod_hide_details": True,
    # ...but only when the boxes would otherwise run into each other (canvas_view.auto_compact_zoom); off (the default) = below 60%.
    "lod_auto": False,
    # What boxes look like then is "lod_mode": "details" (full, just smaller),
    # "names" (title strip) or "gray" (plain grey boxes). It has NO default
    # here on purpose: canvas_view.lod_mode() falls back to lod_hide_details,
    # so an older settings file with the checkbox off keeps full boxes.
    # Where node data (names, nesting, order, layout) is kept when saving:
    # "sidecar" = a <file>.blockliner.json next to the code file (code stays
    # clean apart from the node markers); "embedded" = a block at the end of
    # the code file itself.
    "save_format": "sidecar",
    # Code panel (right side): safe mode protects the node markers (and an
    # embedded metadata block) from edits so the structure can't be broken
    # by accident; unchecked = the panel text is fully editable.
    "safe_mode": True,
    # Show the node marker lines in the panel (and in Export). Unchecked =
    # clean code only.
    "show_markers": True,
    # Typing ( [ { " ' in a code box inserts the closing one too.
    "code_autoclose": True,
    # Code panel edits -> blocks: "line" (when the caret leaves the edited
    # line), "char" (every keystroke) or "manual" (Sync button only).
    "code_sync_mode": "line",
    # Ask (amber banner) before code edits replace or remove blocks.
    "code_sync_confirm": True,
    # The one-time "modifying raw code" warning has been shown.
    "code_edit_warned": False,
    "python_command": "python3",
    # Fingerprints of project run commands the user allowed on this computer (see run_config.py).
    "run_command_ok": [],
    # Open / save windows: "auto" (Blockliner's own on Linux, the system's elsewhere), "blockliner" or "system".
    "file_windows": "auto",
    # Palette and blocks: "colorful" (category colors, icons, room) or "plain" (dark rows).
    "look": "colorful",
    # Print how long loading and drawing take in the terminal, and where the program is if the window stops answering.
    "print_timings": False,
    # A run that dies on a missing package: "ask" before installing it, "always" install, or "never".
    "auto_install_deps": "ask",
    "cpp_compiler": "g++",
    "terminal_command": "gnome-terminal --",
    "category_colors": {},
    "category_order": [],
    # Layer switching shortcuts, as Tk key sequences (no angle brackets).
    "keybinds": {
        "layer_files": "Control-Key-1",
        "layer_nodes": "Control-Key-2",
        "layer_blocks": "Control-Key-3",
        "layer_code": "Control-Key-4",
        # Quick step: Up = one layer toward Files, Down = toward Blocks.
        "layer_up": "Key-Up",
        "layer_down": "Key-Down",
    },
}

ORDER_CONFLICT_CHOICES = [
    ("take", "Take it (other node becomes unassigned)"),
    ("swap", "Swap (other node gets my old number)"),
    ("ask", "Ask me every time"),
]

SAVE_FORMAT_CHOICES = [
    ("sidecar", "Separate .blockliner.json file (default)"),
    ("embedded", "Inside the code file"),
]


def normalize_save_format(value):
    return value if value in ("sidecar", "embedded") else "sidecar"


LAYER_ACTIONS = [
    ("layer_files", "Files layer"),
    ("layer_nodes", "Nodes layer"),
    ("layer_blocks", "Blocks layer"),
    ("layer_code", "Code (toggle)"),
]

# Quick-step shortcuts: move one layer at a time instead of jumping.
LAYER_STEP_ACTIONS = [
    ("layer_up", "Previous layer (toward Files)"),
    ("layer_down", "Next layer (toward Blocks)"),
]
# Everything the shortcut editor in Settings lists.
KEYBIND_ACTIONS = LAYER_ACTIONS + LAYER_STEP_ACTIONS

# Text-entry widgets: a shortcut with no Ctrl/Alt must not fire while one
# of these has focus, or it would steal normal typing / caret movement.
TEXT_INPUT_CLASSES = {
    "Entry",
    "Text",
    "Spinbox",
    "Listbox",
    "Menu",
    "TEntry",
    "TCombobox",
    "TSpinbox",
    "Treeview",
}

_MODIFIER_KEYSYMS = {
    "Control_L",
    "Control_R",
    "Shift_L",
    "Shift_R",
    "Alt_L",
    "Alt_R",
    "Meta_L",
    "Meta_R",
    "Super_L",
    "Super_R",
    "ISO_Level3_Shift",
    "Caps_Lock",
    "Num_Lock",
    "Scroll_Lock",
}


def keybind_from_event(event):
    """Turn a KeyPress event into a Tk sequence like 'Control-Key-1' or
    'Key-Up', or None if it's only a modifier, or a plain printable key
    with no Ctrl/Alt (that would steal normal typing). Named keys such as
    Up, Down, F5 or Prior are fine on their own."""
    if event.keysym in _MODIFIER_KEYSYMS:
        return None
    ctrl = bool(event.state & 0x4)
    alt = bool(event.state & 0x8) or bool(event.state & 0x20000)
    if not (ctrl or alt) and len(event.keysym) <= 1:
        return None
    parts = []
    if ctrl:
        parts.append("Control")
    if alt:
        parts.append("Alt")
    if event.state & 0x1:
        parts.append("Shift")
    parts.append("Key-" + event.keysym)
    return "-".join(parts)


def keybind_is_bare(seq):
    """True when the shortcut has no Ctrl/Alt (so it must not fire while
    the user is typing in a text widget)."""
    return not seq or not ("Control" in seq.split("-") or "Alt" in seq.split("-"))


def keybind_label(seq):
    """'Control-Key-1' -> 'Ctrl+1' for display."""
    if not seq:
        return "(none)"
    out = []
    for part in seq.split("-"):
        if part == "Key":
            continue
        out.append({"Control": "Ctrl"}.get(part, part))
    return "+".join(out)
