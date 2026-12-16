# Blockliner: block_look.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The two looks of the palette and the blocks (pure, no Tk): "colorful" (solid category colors, icons, values in
white bubbles, more room) and "plain" (dark rows with a thin color stripe)."""

CHOICES = (("colorful", "Colorful"), ("plain", "Plain"))
DEFAULT = "colorful"
current = DEFAULT

# plain Unicode signs, not emoji: color emoji can crash Tk on some Linux desktops
ICONS = {
    "Basic": "●",
    "Math": "∑",
    "Control": "↻",
    "Functions": "ƒ",
    "Data Structures": "≡",
    "String Operations": "❝",
    "Modules": "▣",
    "GUI": "▢",
    "Nodes": "◈",
    "Advanced": "⚙",
    "Custom Blocks": "★",
}
DEFAULT_ICON = "◆"


# the designer's widget groups (Containers, Input ...) are not block categories: they take these colours in order
DESIGNER_COLORS = ("#c586c0", "#4ec9b0", "#569cd6", "#dcdcaa", "#ce9178", "#b5cea8", "#f48771", "#4fc1ff")
SECTION_COLORS = {"Layout": "#569cd6", "Events": "#ffb454"}


def designer_color(index):
    return DESIGNER_COLORS[index % len(DESIGNER_COLORS)]


def configure(choice):
    global current
    current = choice if choice in dict(CHOICES) else DEFAULT


def colorful():
    return current == "colorful"


def icon(category):
    return ICONS.get(category, DEFAULT_ICON)


def _rgb(color):
    """(r, g, b) of "#rgb" or "#rrggbb"; None for anything else (a named color)."""
    text = str(color).lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4)) if len(text) == 6 else None
    except ValueError:
        return None


def mix(color, other, amount):
    """`color` over `other`: amount 1.0 is all `color`."""
    a, b = _rgb(color), _rgb(other)
    if a is None or b is None:
        return color
    return "#" + "".join(f"{round(x * amount + y * (1 - amount)):02x}" for x, y in zip(a, b))


def text_on(color):
    """Black or white, whichever reads on `color` (the user may pick any category color)."""
    rgb = _rgb(color)
    if rgb is None:
        return "#111111"
    return "#111111" if 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 128 else "#ffffff"
