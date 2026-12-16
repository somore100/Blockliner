# Blockliner: tour.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The first-run tour (no Tk): the steps, how you move through them, and where the
explanation card goes so it never covers the thing it talks about."""

# Each step: target = which part of the window to outline (resolved in ui_tour.py; None = a centred card);
# layer = switch to this layer first (None = stay); ask = something to try, with done = how the tour notices
# it was done (so it can go on by itself); where = the exact thing to outline for that (default: target).
STEPS = [
    {
        "id": "welcome",
        "target": None,
        "layer": "files",
        "title": "Welcome to Blockliner",
        "text": "Blockliner builds real code out of blocks: you put blocks together, and the code writes itself.\n\n"
        "This tour takes a few minutes and points at the parts of the window. You can try things as you go. "
        "Skip it any time; replay it from Help \u203a Take the tour.",
    },
    {
        "id": "layers",
        "target": "layers",
        "layer": "files",
        "title": "Four layers",
        "text": "These buttons are the layers of your project, from the big picture down to the details:\n\n"
        "\U0001f4c1 Files: your projects and files\n"
        "\U0001f5c2 Nodes: a file is split into nodes, chunks of code that run in order\n"
        "\U0001f9e9 Blocks: the blocks inside one node\n"
        "\U0001f4c4 Code: the code that was generated, always live",
        "ask": "Try it: click Blocks",
        "done": "layer_blocks",
        "where": "layer_blocks",
    },
    {
        "id": "palette",
        "target": "palette",
        "layer": "blocks",
        "title": "The block palette",
        "text": "Every block you can use is in this list on the left, grouped by kind. Click a block, or its \uff0b, to add it "
        "to your workspace. You can also drag it there. The search box at the top finds a block by name.",
        "ask": "Try it: click the \uff0b of the Print block",
        "done": "block_added",
        "where": "palette_add",
    },
    {
        "id": "workspace",
        "target": "workspace",
        "layer": "blocks",
        "title": "Your workspace",
        "text": "Blocks pile up here, top to bottom, and run in that order. On each block: \u270e edits it, \u25b2\u25bc move it, "
        "\u2715 deletes it.\n\n"
        "Tip: Shift+click a first and last block to pick many, then group them into a node. "
        "Ctrl+mouse wheel zooms the blocks.",
    },
    {
        "id": "code",
        "target": "code",
        "layer": "blocks",
        "title": "The generated code",
        "text": "This is the real code your blocks make, and it updates as you build. Each file has one language, chosen in the "
        "Language box (Python, C, C++, C#, Java, JavaScript, Rust, Go or HTML), and its blocks write that language. "
        "Switching language empties the blocks, because blocks can't be converted between languages. "
        "You can also type code here and it turns into blocks.",
    },
    {
        "id": "markers",
        "target": "code",
        "layer": "blocks",
        "title": "Those \u201c$$$blockliner\u201d lines",
        "text": "The lines like  # $$$blockliner:node:main$$$ start  and  ... end  mark where each node begins and ends "
        "inside the code. They are how Blockliner knows which code belongs to which node, so keep them.\n\n"
        "Nodes appear in the code in their run order, top to bottom. Each one has an id (here: main). "
        "You can hide the markers in the code panel's Options menu.",
    },
    {
        "id": "nodes",
        "target": "workspace",
        "layer": "nodes",
        "title": "Nodes",
        "text": "This is the Nodes layer. Every box is one node. Its number is its run order, and a wire means one node "
        "calls another. Drag boxes around; right-click empty space to add a node, or a UI window you design with "
        "buttons and labels (then use \u26a1 Behaviour to say what each button does).",
    },
    {
        "id": "run",
        "target": "run",
        "layer": None,
        "title": "Run it",
        "text": "Run starts the generated code and shows what it prints. The little arrow next to it has more ways to run it, "
        "for example in a terminal.",
    },
    {
        "id": "tabs",
        "target": "tabs",
        "layer": None,
        "title": "Projects and saving",
        "text": "Each open project is a tab. A \u25cf dot on the tab means it has changes that are not saved yet. "
        "Use the File menu to save: Blockliner does not save for you.",
    },
    {
        "id": "help",
        "target": "menus",
        "layer": None,
        "title": "You're all set",
        "text": "Everything in the menus can also be found with the command palette: press Ctrl+Shift+P and type what you "
        "want. Settings has options for scrolling, zooming and more. Have fun building!",
    },
]

TARGETS = {None, "layers", "palette", "workspace", "code", "run", "tabs", "menus"}
WHERE = {"layer_blocks", "palette_add"}
DONE = {"layer_blocks", "block_added"}
LAYERS = {None, "files", "nodes", "blocks"}


class Tour:
    """Where you are in the steps."""

    def __init__(self, steps=None):
        self.steps = list(steps if steps is not None else STEPS)
        self.index = 0

    @property
    def step(self):
        return self.steps[self.index]

    @property
    def first(self):
        return self.index == 0

    @property
    def last(self):
        return self.index == len(self.steps) - 1

    def next(self):
        """Move on; False when already at the end (the tour is over)."""
        if self.last:
            return False
        self.index += 1
        return True

    def back(self):
        if self.first:
            return False
        self.index -= 1
        return True

    def layer_after(self):
        """The layer the current step wants shown, or None to leave it."""
        return self.step.get("layer")

    def progress(self):
        return f"{self.index + 1} / {len(self.steps)}"


def _clamp(v, lo, hi):
    return max(lo, min(v, max(lo, hi)))


def card_position(box, card, window, gap=14):
    """Top-left of the explanation card. box = (x, y, w, h) of the outlined part or None;
    card = (w, h); window = (w, h). The card goes beside the part (right, left, below, above,
    the first that fits completely), else inside its top-left corner, else the window's centre."""
    cw, ch = card
    W, H = window
    if box is None:
        return (_clamp((W - cw) // 2, 0, W - cw), _clamp((H - ch) // 2, 0, H - ch))
    x, y, w, h = box
    sides = [
        (x + w + gap, _clamp(y, 0, H - ch)),
        (x - cw - gap, _clamp(y, 0, H - ch)),
        (_clamp(x, 0, W - cw), y + h + gap),
        (_clamp(x, 0, W - cw), y - ch - gap),
    ]
    for cx, cy in sides:
        if cx >= 0 and cy >= 0 and cx + cw <= W and cy + ch <= H:
            return (cx, cy)
    return (_clamp(x + 24, 0, W - cw), _clamp(y + 24, 0, H - ch))


def outline_rects(box, thickness=3):
    """Four thin rectangles (x, y, w, h) that frame `box` from outside."""
    x, y, w, h = box
    t = thickness
    return [(x - t, y - t, w + 2 * t, t), (x - t, y + h, w + 2 * t, t), (x - t, y, t, h), (x + w, y, t, h)]
