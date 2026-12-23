# Blockliner: ui_zoompreview.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Smooth wheel zoom on the Files/Nodes canvas.

The boxes are real widgets (about 14 each). Resizing all of them on every wheel notch cost ~40 ms per notch at
150 nodes and made them breathe: widths follow the zoom exactly but heights follow font rounding, so the boxes drifted
6-8% off the positions. While the wheel is turning, the boxes are therefore hidden and drawn as flat stand-ins
(frame, title strip, name) whose size is exactly model size x zoom; wires and groups are scaled with the canvas
and the grid is redrawn. apply_zoom() puts the real boxes back once at the final zoom.

A stand-in has the shape the real box will have at the zoom it is drawn for: below the "zoomed out" limit a box is only
its title strip, so the stand-in is too, or the box would jump when the wheel stops. And when the real boxes have to be
rebuilt for that, the stand-ins stay on screen until the new boxes are drawn over them.

Boxes that are only resized do not scale in a straight line (fonts stop shrinking, paddings round), so when the wheel
stops the real boxes are first resized while still hidden, their sizes read, and the stand-ins ease to exactly those
sizes (zoom_preview_fit / zoom_preview_morph) before the real boxes take over."""

import tkinter as tk

HEADER_H = 36  # a box's title strip, in model units
MORPH_STEPS, MORPH_MS = 4, 16  # the stand-ins ease to the real size in about a tenth of a second
FILE_STRIP_W = 190  # a file box's width once it is only a strip (ui_canvas.render_files_view)
LINEAR_FROM = 0.8  # from this zoom up, a box's size is close enough to its model size x zoom to scale it
COMPACT_PAD = 4  # pixels a compact box is larger than its strip (ui_canvasview._fix_compact_size)
FULL_H_GUESS = 100  # a full box's height (model units) when only its compact form has ever been seen
TITLE_MAX = 30


class ZoomPreviewMixin:
    _zprev = None  # while a preview shows: {"entries": [...], "zoom": the zoom the canvas items are at}

    def shown_canvas_zoom(self):
        """The zoom the items on the canvas are at right now (a preview may be ahead of the real boxes)."""
        if self._zprev is not None:
            return self._zprev["zoom"]
        return self._rendered_zoom or 1.0

    def _preview_items(self):
        boxes = self._filesview_boxes if self.view_mode == "files" else self._fileview_boxes
        return list((boxes or {}).items())

    def _preview_sources(self):
        return [pair for _key, pair in self._preview_items()]

    @staticmethod
    def _preview_text(box):
        """The first label's text in the box: its name."""
        todo = list(box.winfo_children())
        while todo:
            w = todo.pop(0)
            if w.winfo_class() == "Label" and w.cget("text"):
                return str(w.cget("text")).replace("\U0001f4c4 ", "")[:TITLE_MAX]
            todo.extend(w.winfo_children())
        return ""

    def _zoom_preview_begin(self):
        c = self.workspace_canvas
        rz = self._rendered_zoom or 1.0
        entries = []
        self._auto_limit_cache = None  # the boxes may have been moved since: look again
        compact_now = self._rendered_look not in (None, "full")
        heights = self.__dict__.setdefault("_full_box_heights", {})  # model units, by box key, once seen in full
        for key, (win, box) in self._preview_items():
            try:
                x, y = c.coords(win)
                w, h = box.winfo_width(), box.winfo_height()
                if w < 20 or h < 10:  # never shown yet: use what it asked for
                    w, h = box.winfo_reqwidth(), box.winfo_reqheight()
                kids = box.winfo_children()
                strip = kids[0].cget("bg") if kids else "#2a5a8a"
                body = box.cget("bg")
                edge = box.cget("highlightbackground")
                title = self._preview_text(box)
            except tk.TclError:
                continue
            if compact_now:  # what is on the canvas is the strip alone: its width is the box's, its height is not
                mw, full_h = max(1.0, (w - COMPACT_PAD) / rz), heights.get((self.view_mode, key), FULL_H_GUESS)
            else:
                mw, full_h = w / rz, h / rz
                heights[(self.view_mode, key)] = full_h
            # Hidden until placed (_place_stand_ins): at (0, 0) they would show for as long as the screen is redrawn
            # before that, a lone title at the canvas origin.
            frame = c.create_rectangle(0, 0, 1, 1, fill=body, outline=edge, width=2, tags=("zprev",), state="hidden")
            band = c.create_rectangle(0, 0, 1, 1, fill=strip, outline="", tags=("zprev",), state="hidden")
            name = c.create_text(0, 0, text=title, anchor="w", fill="#ffffff", tags=("zprev",), state="hidden")
            c.itemconfigure(win, state="hidden")
            entries.append(
                {
                    "key": key,
                    "box": box,
                    "win": win,
                    "x": x / rz,
                    "y": y / rz,
                    "w": mw,
                    "h": full_h,
                    "strip": strip,
                    "body": body,
                    "frame": frame,
                    "band": band,
                    "name": name,
                }
            )
        self._zprev = {"entries": entries, "zoom": rz}
        if not compact_now and rz < LINEAR_FROM:
            # Measuring redraws the screen, and the real boxes are hidden by now: the stand-ins go where they were, at
            # the size they had, so that redraw shows no change.
            self._place_stand_ins(rz, 0.0)
            self._measure_model_sizes(entries, heights)

    def _size_key(self, e):
        """What a box's size at zoom 1 depends on: which box it is (rebuilt boxes are new widgets), and, on the Nodes
        layer, the size the node was given."""
        extra = None
        if self.view_mode != "files":
            try:
                extra = self._node_size(e["key"])
            except (AttributeError, KeyError, TypeError):
                pass
        return (self.view_mode, str(e["box"]), extra)

    def _measure_model_sizes(self, entries, heights):
        """Where boxes were drawn small, their size is not the model size times the zoom (the text has stopped
        shrinking), and scaling that up would give shapes far bigger than the real boxes. So read each box's size at
        zoom 1 instead: resize the hidden boxes to it, read it, and leave them for zoom_preview_fit / apply_zoom.
        The sizes are kept per box (_size_key), so only the first zoom after the boxes were built pays for it."""
        cache = self.__dict__.setdefault("_model_size_cache", {})
        keys = [self._size_key(e) for e in entries]
        if not all(k in cache for k in keys):
            target, self.canvas_zoom = self.canvas_zoom, 1.0
            try:
                self._resize_boxes_now()
                for e, k in zip(entries, keys):
                    try:
                        cache[k] = (float(e["box"].winfo_reqwidth()), float(e["box"].winfo_reqheight()))
                    except tk.TclError:
                        cache.pop(k, None)
            finally:
                self.canvas_zoom = target
            for old in set(cache) - set(keys):  # boxes that no longer exist
                del cache[old]
        for e, k in zip(entries, keys):
            if k in cache:
                e["w"], e["h"] = cache[k]
                heights[(self.view_mode, e["key"])] = e["h"]

    def _resize_boxes_now(self):
        """The fonts and sizes of the real boxes at self.canvas_zoom (they are hidden), laid out."""
        for key, f in (self._zoom_fonts or {}).items():
            want = self._zfont_size(key[0])
            if int(f.cget("size")) != want:
                f.configure(size=want)
        for w, fn in list(self._zoom_hooks or []):
            try:
                if w.winfo_exists():
                    fn()
            except tk.TclError:
                pass
        self.update_idletasks()

    def zoom_preview_update(self, mx, my, sx, sy, z):
        """Show the canvas at zoom z with the model point (mx, my) at screen point (sx, sy)."""
        if not self.canvas_layer_active():
            return
        c = self.workspace_canvas
        if self._zprev is None:
            self._zoom_preview_begin()
        zp = self._zprev["zoom"]
        self._set_view_origin(mx * z - sx, my * z - sy)
        for e in self._zprev["entries"]:
            e.pop("fit", None)  # a measured size belongs to one zoom
        self._place_stand_ins(z, 0.0)
        if zp:
            f = z / zp
            c.scale("wire", 0, 0, f, f)
            c.scale("group", 0, 0, f, f)
        self._zprev["zoom"] = z
        self.redraw_grid()

    def _place_stand_ins(self, z, eased):
        """Draw the stand-ins for zoom z. eased 0 = the straight-line size, 1 = the measured size of the real box."""
        c = self.workspace_canvas
        size = max(5, int(round(10 * z)))
        look = self._look_at(z)
        for e in self._zprev["entries"]:
            x0, y0 = e["x"] * z, e["y"] * z
            if look == "full":
                w, h = e["w"] * z, e["h"] * z
                band_h = min(HEADER_H * z, e["h"] * z)
            else:  # the strip alone, exactly as ui_canvasview._fix_compact_size draws it
                strip_w = FILE_STRIP_W if self.view_mode == "files" else e["w"]  # a file's strip has its own width
                w, h = max(1, round(strip_w * z)) + COMPACT_PAD, max(1, round(HEADER_H * z)) + COMPACT_PAD
                band_h = h
            if "fit" in e:
                w, h = w + (e["fit"][0] - w) * eased, h + (e["fit"][1] - h) * eased
                band_h = min(band_h, h)
            c.coords(e["frame"], x0, y0, x0 + w, y0 + h)
            c.coords(e["band"], x0, y0, x0 + w, y0 + band_h)
            c.coords(e["name"], x0 + 8 * z, y0 + band_h / 2)
            if not e.get("shown"):  # created hidden: only now are they where they belong
                c.itemconfigure(e["frame"], state="normal")
                c.itemconfigure(e["band"], state="normal")
                e["shown"] = True
            c.itemconfigure(e["band"], fill="#5a5a5a" if look == "gray" else e["strip"])
            c.itemconfigure(e["name"], font=("Segoe UI", size, "bold"), state="normal" if size >= 6 and look != "gray" else "hidden")

    def zoom_preview_fit(self):
        """Resize the real boxes to the final zoom while they are hidden and read the size each one takes. False when
        there is nothing to do: no stand-ins, or the boxes will be rebuilt anyway (their strip size is predicted)."""
        zp = self._zprev
        if zp is None or self._look_now() != self._rendered_look or not self._canvas_box_widgets():
            return False
        self._resize_boxes_now()
        for e in zp["entries"]:
            try:
                e["fit"] = (e["box"].winfo_reqwidth(), e["box"].winfo_reqheight())
            except tk.TclError:
                e.pop("fit", None)
        return True

    def zoom_preview_morph(self, done, step=0):
        """Ease the stand-ins to the sizes zoom_preview_fit measured, then call done()."""
        if self._zprev is None:
            return
        step += 1
        self._place_stand_ins(self._zprev["zoom"], min(1.0, step / MORPH_STEPS))
        if step >= MORPH_STEPS:
            self._morph_job = None
            done()
        else:
            self._morph_job = self.after(MORPH_MS, lambda: self.zoom_preview_morph(done, step))

    def zoom_preview_clear(self):
        """The real boxes are on the canvas now: the stand-ins go."""
        self.workspace_canvas.delete("zprev")

    def zoom_preview_end(self, keep_shapes=False):
        """Show the real boxes again. The wires and groups go back to the scale of the real boxes, which is what
        rescale_canvas_layer / rerender_canvas_layer expect. The stand-ins go too, unless the boxes are about to be
        rebuilt (keep_shapes): then they stay, with the old boxes hidden, until zoom_preview_clear()."""
        prev, self._zprev = self._zprev, None
        if prev is None:
            return
        c = self.workspace_canvas
        if not keep_shapes:
            c.delete("zprev")
            for e in prev["entries"]:
                try:
                    c.itemconfigure(e["win"], state="normal")
                except tk.TclError:
                    pass
        rz = self._rendered_zoom or 1.0
        if prev["zoom"]:
            f = rz / prev["zoom"]
            c.scale("wire", 0, 0, f, f)
            c.scale("group", 0, 0, f, f)
