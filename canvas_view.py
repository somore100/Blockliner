# Blockliner: canvas_view.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Pure helpers for canvas zoom and the coordinate grid (no Tk)."""

import math

ZOOM_MIN = 0.3  # further out nothing can be read; boxes are already compact long before this
ZOOM_MAX = 4.0
ZOOM_STEP = 1.1
# Setting "zoom_speed": how much one wheel notch zooms.
ZOOM_SPEED_CHOICES = [("slow", "Slow", 1.04), ("normal", "Normal", 1.08), ("fast", "Fast", 1.15)]
DEFAULT_ZOOM_SPEED = "slow"

# Setting "zoom_around": which point stays still while the wheel zooms.
ZOOM_AROUND_CHOICES = [("pointer", "Mouse pointer"), ("centre", "Centre of the view")]
DEFAULT_ZOOM_AROUND = "pointer"


def zoom_anchor_point(settings, pointer, size):
    """Screen point (x, y) that stays put when zooming: the pointer, or the
    middle of a canvas of `size` (w, h) when the setting is "centre"."""
    mode = (settings if isinstance(settings, dict) else {}).get("zoom_around", DEFAULT_ZOOM_AROUND)
    if mode == "centre":
        return size[0] / 2, size[1] / 2
    return pointer


# Setting "zoom_feel": how the wheel moves the view. Smooth glides to the new zoom (flat stand-ins are drawn on the way,
# the real boxes come back once it has settled); classic jumps one step per notch, as before.
ZOOM_FEEL_CHOICES = [("smooth", "Smooth: glides to the new zoom"), ("classic", "Classic: one jump per wheel notch")]
DEFAULT_ZOOM_FEEL = "smooth"
ZOOM_EASE = 0.35  # the share of the remaining distance (in zoom steps, on a log scale) covered per frame
ZOOM_FRAME_MS = 16


def zoom_feel(settings):
    value = (settings if isinstance(settings, dict) else {}).get("zoom_feel", DEFAULT_ZOOM_FEEL)
    return value if value in dict(ZOOM_FEEL_CHOICES) else DEFAULT_ZOOM_FEEL


def ease_zoom(shown, target, rate=ZOOM_EASE):
    """The zoom one frame later when gliding from `shown` to `target`: equal steps on a log scale, so zooming in and
    out feel the same, and the last bit snaps to the target instead of crawling."""
    if shown <= 0 or target <= 0 or abs(target / shown - 1) < 0.004:
        return target
    return shown * (target / shown) ** rate


# Setting "zoom_style": what the boxes do while the wheel turns.
ZOOM_STYLE_CHOICES = [
    ("auto", "Automatic: flat stand-ins when there are many boxes"),
    ("live", "Always resize the real boxes (smooth with few boxes)"),
    ("fast", "Always use flat stand-ins while zooming"),
]
DEFAULT_ZOOM_STYLE = "auto"
PREVIEW_MIN_BOXES = 25  # "auto" uses stand-ins from this many boxes on


def use_zoom_preview(settings, box_count):
    """True when wheel zoom should draw stand-ins instead of resizing every real box."""
    style = (settings if isinstance(settings, dict) else {}).get("zoom_style", DEFAULT_ZOOM_STYLE)
    if style == "fast":
        return True
    if style == "live":
        return False
    return box_count >= PREVIEW_MIN_BOXES


# While the wheel is turning the boxes are drawn as flat stand-ins that scale exactly with the zoom; the real
# boxes are put back once, this many milliseconds after the last notch.
ZOOM_SETTLE_MS = 160
NODE_W, NODE_MIN_W, NODE_MIN_H = 215, 120, 36  # node box size on the canvas (model units)


def zoom_factor(settings):
    speed = (settings if isinstance(settings, dict) else {}).get("zoom_speed", DEFAULT_ZOOM_SPEED)
    return next((f for k, _l, f in ZOOM_SPEED_CHOICES if k == speed), next(f for k, _l, f in ZOOM_SPEED_CHOICES if k == DEFAULT_ZOOM_SPEED))


def resize_node_rect(x, y, w, h, edges, dx, dy, min_w=NODE_MIN_W, min_h=NODE_MIN_H):
    """(x, y, w, h) after pulling `edges` ("n", "se", ...) by dx/dy model
    units; the opposite edge stays put and the size never goes below min."""
    if "e" in edges:
        w = max(min_w, w + dx)
    if "s" in edges:
        h = max(min_h, h + dy)
    if "w" in edges:
        d = min(dx, w - min_w)
        x, w = x + d, w - d
    if "n" in edges:
        d = min(dy, h - min_h)
        y, h = y + d, h - d
    return x, y, w, h


# Grid spacing candidates in model units; the smallest one that is at least
# MIN_GRID_PX apart on screen is used, so the grid stays readable at any zoom.
GRID_STEPS = [10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000, 25000, 100000]
MIN_GRID_PX = 40


# Below this zoom, boxes are drawn compact (coloured title only) when the
# "hide details when zoomed out" setting is on - fonts and paddings stop
# shrinking at small sizes, so full boxes would balloon and overlap.
LOD_ZOOM = 0.6


def compact_at(zoom, enabled=True):
    try:
        return bool(enabled) and float(zoom) < LOD_ZOOM
    except (TypeError, ValueError):
        return False


# What a box looks like when zoomed out past LOD_ZOOM (setting "lod_mode"):
# "details" = the full box, just smaller; "names" = coloured title strip only;
# "gray" = a plain grey box, no text (quietest overview).
LOD_MODE_CHOICES = [
    ("details", "Show all details (boxes just get smaller)"),
    ("names", "Names only (coloured title strip)"),
    ("gray", "Plain gray boxes (no text)"),
]
LOD_MODES = tuple(k for k, _v in LOD_MODE_CHOICES)


def lod_mode(settings):
    """The zoomed-out look from the settings. Older settings only had the
    checkbox "lod_hide_details": on = "names", off = "details"."""
    settings = settings if isinstance(settings, dict) else {}
    mode = settings.get("lod_mode")
    if mode in LOD_MODES:
        return mode
    return "details" if settings.get("lod_hide_details") is False else "names"


def box_look(zoom, mode):
    """How boxes are drawn at this zoom: "full", "names" or "gray"."""
    if mode not in ("names", "gray") or not compact_at(zoom):
        return "full"
    return mode


def clamp_zoom(z):
    try:
        z = float(z)
    except (TypeError, ValueError):
        return 1.0
    if z != z:  # NaN
        return 1.0
    return max(ZOOM_MIN, min(ZOOM_MAX, z))


def zoom_after_wheel(z, step, factor=ZOOM_STEP):
    """step < 0 = wheel up = zoom in, step > 0 = zoom out."""
    return clamp_zoom(z / factor if step > 0 else z * factor) if step else clamp_zoom(z)


def grid_step(zoom, min_px=MIN_GRID_PX):
    for s in GRID_STEPS:
        if s * zoom >= min_px:
            return s
    return GRID_STEPS[-1]


def grid_values(lo, hi, step):
    """Multiples of `step` inside [lo, hi] (model units)."""
    if step <= 0 or hi < lo:
        return []
    first = math.ceil(lo / step)
    last = math.floor(hi / step)
    if last - first > 400:  # absurd request (huge window, tiny step): refuse
        return []
    return [k * step for k in range(first, last + 1)]


def anchor_view_origin(anchor_model, screen_pt, zoom):
    """Canvas coordinate that must sit at the canvas's top-left so that
    `anchor_model` (model units) appears at `screen_pt` (pixels) at `zoom`."""
    return anchor_model * zoom - screen_pt
