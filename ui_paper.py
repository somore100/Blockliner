# Blockliner: ui_paper.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Paper preview for the UI designer (pure, no Tk): where each widget of a
UITree is drawn on the design surface. A rough layouter, not the real toolkit:
grid children get rows/columns sized by their contents, place children go at
their x/y, anything else is stacked. Real widgets are never created here, so
it works for any pack. The Tk side is in designer_editor.py."""

import re

# key -> (label, paper width, paper height)
DEVICES = {
    "desktop": ("Computer", 560, 380),
    "phone": ("Phone", 240, 440),
    "tablet": ("Tablet", 400, 520),
}
DEFAULT_DEVICE = "desktop"
GAP = 6  # space between stacked children
PAD = 8  # inside a container
TAB_STRIP = 24  # height of a notebook's row of tabs


DEFAULT_FONT = ("Helvetica", 9)
FONT_STYLES = ("bold", "italic", "underline", "overstrike")


def parse_font(value):
    """(family, size, [styles]) from a Tk font value: "Arial 12 bold",
    "{Segoe UI} 12", ("Arial", 12, "bold") or None (the default font)."""
    if isinstance(value, (list, tuple)):
        parts = [str(v) for v in value]
    elif isinstance(value, str) and value.strip():
        parts, buf, depth = [], "", 0
        for ch in value.strip():
            if ch == "{":
                depth += 1
                if depth == 1:
                    continue
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    parts.append(buf)
                    buf = ""
                    continue
            if ch.isspace() and depth == 0:
                if buf:
                    parts.append(buf)
                    buf = ""
                continue
            buf += ch
        if buf:
            parts.append(buf)
    else:
        return DEFAULT_FONT[0], DEFAULT_FONT[1], []
    family = parts[0] if parts else DEFAULT_FONT[0]
    size, styles = DEFAULT_FONT[1], []
    for p in parts[1:]:
        if p.lstrip("-").isdigit():
            size = abs(int(p)) or DEFAULT_FONT[1]
        elif p in FONT_STYLES and p not in styles:
            styles.append(p)
    return family, size, styles


def format_font(family, size, styles=()):
    """The Tk font string for parse_font's parts ("{Segoe UI} 12 bold")."""
    family = (family or DEFAULT_FONT[0]).strip()
    fam = "{" + family + "}" if any(c.isspace() for c in family) else family
    return " ".join([fam, str(int(size))] + [s for s in FONT_STYLES if s in styles])


def restyle(value, family=None, size=None, toggle=None, step=None):
    """The font value after one formatting change: a new family, a new size (or `step` points more or fewer), or a
    style turned on / off (`toggle` is one of FONT_STYLES). Other parts stay as they were."""
    fam, points, styles = parse_font(value)
    if family:
        fam = family
    if size is not None:
        points = size
    if step:
        points += step
    points = max(4, min(int(points), 200))
    if toggle in FONT_STYLES:
        styles = [s for s in styles if s != toggle] if toggle in styles else styles + [toggle]
    return format_font(fam, points, styles)


def device_size(device):
    _label, w, h = DEVICES.get(device) or DEVICES[DEFAULT_DEVICE]
    return w, h


def paper_size(tree, device):
    """The paper for this design: on Computer it is the window's own Size (what the program opens at), so what sticks
    out of the paper sticks out of the window; Phone and Tablet are fixed shapes to try the layout in."""
    if device == DEFAULT_DEVICE:
        m = re.match(r"\s*(\d+)x(\d+)", str(tree.root["props"].get("geometry") or ""))
        if m:
            return max(120, int(m.group(1))), max(80, int(m.group(2)))
    return device_size(device)


def _num(value, fallback=0):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else fallback


def natural_size(node, wdef):
    """(w, h) a leaf widget would take, from its text / width prop / default size."""
    w, h = (wdef["default_size"] if wdef else None) or (80, 24)
    props = node["props"]
    size = parse_font(props.get("font"))[1]
    k = size / DEFAULT_FONT[1]  # bigger text, bigger widget
    cw, lh = 7 * k, 16 * k
    h = max(h, round(lh + 8))
    text = props.get("text")
    if isinstance(text, str) and text:
        w = max(w if node["type"] != "label" else 0, round(cw * len(text) + 20))
    if isinstance(props.get("width"), int) and props["width"] > 0:
        w = round(cw * props["width"] + 10)
    if isinstance(props.get("height"), int) and props["height"] > 0 and node["type"] in ("text", "listbox"):
        h = round(lh * props["height"] + 8)
    return w, h


VIRTUAL = frozenset({"menubar", "menu", "menuitem", "menusep"})  # not boxes on the paper: the menu bar is a strip


def _kids(node):
    return [c for c in node["children"] if isinstance(c, dict) and c["type"] not in VIRTUAL]


def _groups(node):
    grid, place, stack = [], [], []
    for c in _kids(node):
        lay = c["layout"]
        manager = lay.get("manager")
        if manager == "pack":
            stack.append(c)  # arranged by side in _arrange
        elif manager == "grid" or (manager is None and ("row" in lay or "column" in lay)):
            grid.append(c)
        elif manager == "place" or (manager is None and ("x" in lay or "y" in lay)):
            place.append(c)
        else:
            stack.append(c)
    return grid, place, stack


class Paper:
    def __init__(self, tree, pack):
        self.tree, self.pack = tree, pack
        self._size = {}
        self.tracks = {}  # container id -> (col x, col widths, row y, row heights), relative

    def measure(self, node):
        key = node["id"]
        if key in self._size:
            return self._size[key]
        wdef = self.pack.widget(node["type"])
        if node["children"]:
            rel, cw, ch = self._arrange(node)
            base = natural_size(node, wdef)
            size = (
                max(base[0] if node["id"] != self.tree.root["id"] else 0, cw + PAD),
                max(base[1] if node["id"] != self.tree.root["id"] else 0, ch + PAD),
            )
        else:
            size = natural_size(node, wdef)
        self._size[key] = size
        return size

    def _arrange(self, node):
        """({child id: (dx, dy, w, h)}, content width, content height)."""
        grid, place, stack = _groups(node)
        rel, right, bottom = {}, 0, 0
        if grid:
            cols, rows = {}, {}
            for c in grid:
                lay, (w, h) = c["layout"], self.measure(c)
                w += 2 * _num(lay.get("padx"))
                h += 2 * _num(lay.get("pady"))
                if _num(lay.get("columnspan"), 1) <= 1:
                    cols[_num(lay.get("column"))] = max(cols.get(_num(lay.get("column")), 0), w)
                if _num(lay.get("rowspan"), 1) <= 1:
                    rows[_num(lay.get("row"))] = max(rows.get(_num(lay.get("row")), 0), h)
            xs, ys, x, y = {}, {}, PAD, PAD
            for k in sorted(cols):
                xs[k] = x
                x += cols[k]
            for k in sorted(rows):
                ys[k] = y
                y += rows[k]
            self.tracks[node["id"]] = (xs, cols, ys, rows)
            for c in grid:
                lay, (w, h) = c["layout"], self.measure(c)
                col, row = _num(lay.get("column")), _num(lay.get("row"))
                cx = xs.get(col, PAD) + _num(lay.get("padx"))
                cy = ys.get(row, PAD) + _num(lay.get("pady"))
                rel[c["id"]] = (cx, cy, w, h)
                right, bottom = max(right, cx + w), max(bottom, cy + h)
        for c in place:
            lay, (w, h) = c["layout"], self.measure(c)
            w, h = _num(lay.get("width"), w), _num(lay.get("height"), h)
            rel[c["id"]] = (_num(lay.get("x")), _num(lay.get("y")), w, h)
            right, bottom = max(right, _num(lay.get("x")) + w), max(bottom, _num(lay.get("y")) + h)
        tabs = [c for c in stack if c["layout"].get("manager") == "tab"]
        stack = [c for c in stack if c["layout"].get("manager") != "tab"]
        for c in tabs:  # every page fills the area under the row of tabs; the designer shows one
            w, h = self.measure(c)
            rel[c["id"]] = (0, TAB_STRIP, w, h)
            right, bottom = max(right, w), max(bottom, TAB_STRIP + h)
        y = bottom + GAP if bottom else PAD
        x_left, row_h = PAD, 0  # pack: top/bottom stack down; left/right sit side by side in the row below
        for c in stack:
            w, h = self.measure(c)
            lay = c["layout"]
            if lay.get("manager") == "pack" and lay.get("side") in ("left", "right"):
                rel[c["id"]] = (x_left, y, w, h)
                x_left += w + GAP
                row_h = max(row_h, h)
                right, bottom = max(right, x_left), max(bottom, y + row_h)
                continue
            if row_h:  # a row of left/right widgets ends before the next top/bottom one
                y, x_left, row_h = y + row_h + GAP, PAD, 0
            rel[c["id"]] = (PAD, y, w, h)
            right, bottom, y = max(right, PAD + w), y + h, y + h + GAP
        return rel, right, bottom

    def boxes(self, paper_w, paper_h, skip=()):
        """[{id, type, x, y, w, h, depth}] parent-first, so later = on top. Widgets whose id is in `skip` (and
        everything inside them) are left out: the screens that are not being looked at."""
        out = []
        root = self.tree.root

        def walk(node, x, y, w, h, depth):
            out.append({"id": node["id"], "type": node["type"], "x": x, "y": y, "w": w, "h": h, "depth": depth})
            if node["children"]:
                rel, _cw, _ch = self._arrange(node)
                for c in _kids(node):
                    if c["id"] in skip:
                        continue
                    dx, dy, cw, ch = rel[c["id"]]
                    if c["layout"].get("manager") == "tab":  # a page fills the notebook under its tabs
                        cw, ch = w, max(0, h - TAB_STRIP)
                    walk(c, x + dx, y + dy, cw, ch, depth + 1)

        walk(root, 0, 0, paper_w, paper_h, 0)
        return out


def hit_test(boxes, x, y):
    """Id of the topmost (deepest, latest) box containing the point, or None."""
    for b in reversed(boxes):
        if b["x"] <= x <= b["x"] + b["w"] and b["y"] <= y <= b["y"] + b["h"]:
            return b["id"]
    return None
