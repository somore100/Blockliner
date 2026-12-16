# Blockliner: ui_stick.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What a freely placed widget does when its window (or box) is resized (pure, no Tk).

The design keeps plain x / y / width / height at the size it was drawn. `stick_x` and `stick_y` say what should move
with a resize, and are written as place()'s relative options, so at the drawn size nothing shifts:

    right / bottom   keeps its distance from that edge       x=-90, relx=1.0
    center / middle  keeps its distance from the middle      x=-40, relx=0.5
    stretch          keeps both distances, so it grows       x=10, width=-20, relwidth=1.0

`restore` turns those options back into stick settings when code is read into the designer."""

import ui_paper

# (stick key, position key, size key, place's position option, size option)
AXES = (("stick_x", "x", "width", "relx", "relwidth"), ("stick_y", "y", "height", "rely", "relheight"))
END = ("right", "bottom")
MIDDLE = ("center", "middle")


def parent_size(tree, pack, parent):
    """(width, height) the parent is drawn at."""
    if parent is tree.root:
        return ui_paper.paper_size(tree, ui_paper.DEFAULT_DEVICE)
    natural = ui_paper.Paper(tree, pack).measure(parent)
    return tuple(int(parent["layout"].get(k) or natural[i]) for i, k in enumerate(("width", "height")))


def write(values, tree, pack, node):
    """(place values, extra place options) for `node`; `values` is its layout without manager and extra."""
    values = dict(values)
    wanted = [values.pop(key, None) for key, *_ in AXES]
    extra = {}
    if not any(wanted):
        return values, extra
    total = parent_size(tree, pack, tree.parent_of(node["id"]))
    natural = ui_paper.Paper(tree, pack).measure(node)
    for i, ((_key, pos, size, rel_pos, rel_size), how) in enumerate(zip(AXES, wanted)):
        if how in END:
            values[pos] = int(values.get(pos) or 0) - total[i]
            extra[rel_pos] = "1.0"
        elif how in MIDDLE:
            values[pos] = int(values.get(pos) or 0) - total[i] // 2
            extra[rel_pos] = "0.5"
        elif how == "stretch":
            values[size] = int(values.get(size) or natural[i]) - total[i]
            extra[rel_size] = "1.0"
    return values, extra


def restore(tree, pack):
    """Turn the relative options `write` produced back into stick settings, outermost widgets first."""
    if "stick_x" not in {p["key"] for p in (pack.layouts.get("place") or {}).get("props", [])}:
        return
    for node in list(tree.walk()):
        layout = node["layout"]
        extra = layout.get("extra")
        if layout.get("manager") != "place" or not extra:
            continue
        total = parent_size(tree, pack, tree.parent_of(node["id"]))
        extra = dict(extra)
        for i, (key, pos, size, rel_pos, rel_size) in enumerate(AXES):
            if extra.get(rel_pos) == "1.0":
                layout[key] = END[i]
                layout[pos] = int(layout.get(pos) or 0) + total[i]
                del extra[rel_pos]
            elif extra.get(rel_pos) == "0.5":
                layout[key] = MIDDLE[i]
                layout[pos] = int(layout.get(pos) or 0) + total[i] // 2
                del extra[rel_pos]
            elif extra.get(rel_size) == "1.0" and isinstance(layout.get(size), int):
                layout[key] = "stretch"
                layout[size] = layout[size] + total[i]
                del extra[rel_size]
        if extra:
            layout["extra"] = extra
        else:
            layout.pop("extra", None)
