# Blockliner: block_zoom.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Zoom of the Blocks layer (no Tk): the scale steps, and what the mouse wheel does.

The blocks are ordinary widgets, so zooming means drawing them again with bigger or
smaller fonts and heights (see BlockWidget._f / _px), not scaling a canvas.
"""

STEPS = (
    0.41,
    0.44,
    0.48,
    0.51,
    0.54,
    0.58,
    0.62,
    0.67,
    0.71,
    0.76,
    0.82,
    0.87,
    0.93,
    1.0,
    1.07,
    1.14,
    1.23,
    1.31,
    1.4,
    1.5,
    1.61,
    1.72,
    1.84,
    1.97,
    2.1,
    2.25,
    2.41,
)  # about 7% apart: smooth, 40% to 250%
MIN_FONT = 6

WHEEL_CHOICES = [
    ("ctrl", "Wheel scrolls, Ctrl+wheel zooms"),
    ("wheel", "Wheel zooms, Ctrl+wheel scrolls"),
]


def normalize_wheel(value):
    return "wheel" if value == "wheel" else "ctrl"


def wheel_action(mode, ctrl):
    """'zoom' or 'scroll' for a wheel turn in the Blocks layer."""
    zoom_with_ctrl = normalize_wheel(mode) == "ctrl"
    return "zoom" if ctrl == zoom_with_ctrl else "scroll"


def next_scale(current, direction):
    """The step above (direction > 0) or below (direction < 0) `current`; stops at the ends."""
    here = min(range(len(STEPS)), key=lambda i: abs(STEPS[i] - current))
    return STEPS[max(0, min(len(STEPS) - 1, here + (1 if direction > 0 else -1)))]


def scaled_font_size(size, scale):
    return max(MIN_FONT, round(size * scale))


def scaled_px(px, scale):
    return max(1, round(px * scale))
